from django.shortcuts import render, redirect, get_object_or_404
from .models import Category, Region, Article
from users.models import JournalistProfile
from .forms import ArticleForm
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.utils import timezone
from organisations.models import PublisherMembership
# Create your views here.


def category_list(request):
    
    categories = Category.objects.all().order_by("name")
    
    context = {
        "categories": categories,
    }
    
    return render(request, "content/categories/category_list.html", context)


def region_list(request):

    regions = Region.objects.filter(
        region_type="province",
        is_active=True
    ).order_by("name")

    context = {
        "regions": regions,
    }

    return render(request, "content/regions/region_list.html", context)


def region_selection(request):

    provinces = Region.objects.filter(region_type="province", is_active=True).order_by("name")

    municipalities = Region.objects.filter(
        region_type__in=[
            "district_municipality",
            "metropolitan_municipality"
        ],
        is_active=True
    ).order_by("name")

    local_municipalities = Region.objects.filter(
        region_type="local_municipality",
        is_active=True
    ).order_by("name")

    local_by_parent = {}

    for local in local_municipalities:
        local_by_parent.setdefault(local.parent_id, []).append({
            "id": local.id,
            "name": local.name,
        })

    municipalities_by_province = {}

    for municipality in municipalities:
        municipalities_by_province.setdefault(
            municipality.parent_id, []
        ).append({
            "id": municipality.id,
            "name": municipality.name,
            "type": municipality.region_type,
            "children": local_by_parent.get(municipality.id, []),
        })

    region_data = []

    for province in provinces:
        region_data.append({
            "id": province.id,
            "name": province.name,
            "municipalities": municipalities_by_province.get(
                province.id, []
            ),
        })

    context = {
        "region_data": region_data,
    }

    return render(request, "content/regions/region_selection.html", context)



@login_required
def article_create(request):

    try:
        journalist = request.user.journalist_profile

    except JournalistProfile.DoesNotExist:
        messages.error(
            request,
            "You must have a journalist profile to create articles."
        )
        return redirect("home")

    article = Article(
        journalist=journalist,
        editor=None,
        status="draft"
    )

    if request.method == "POST":
        form = ArticleForm(
            request.POST,
            request.FILES,
            journalist=journalist,
            instance=article
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "Your article draft has been created successfully."
            )
            return redirect("article_list")

    else:
        form = ArticleForm(
            journalist=journalist,
            instance=article
        )

    return render(
        request,
        "content/articles/article_form.html",
        {"form": form}
    )



@login_required
def article_edit(request, article_id):

    try:
        journalist = request.user.journalist_profile
    except JournalistProfile.DoesNotExist:
        messages.error(
            request,
            "You must have a journalist profile to edit articles."
        )
        return redirect("home")

    article = get_object_or_404(
        Article,
        pk=article_id,
        journalist=journalist
    )

    if article.status not in ["draft", "changes_requested"]:
        messages.error(
            request,
            "This article can no longer be edited."
        )
        return redirect("article_list")

    if request.method == "POST":

        form = ArticleForm(
            request.POST,
            request.FILES,
            journalist=journalist,
            instance=article
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "Your article has been updated successfully."
            )

            return redirect("article_list")

    else:

        form = ArticleForm(
            journalist=journalist,
            instance=article
        )

    context = {
        "form": form,
        "article": article,
    }

    return render(
        request,
        "content/articles/article_form.html",
        context
    )


@login_required
@require_POST
def article_submit(request, article_id):

    try:
        journalist = request.user.journalist_profile

    except JournalistProfile.DoesNotExist:
        messages.error(
            request,
            "You must have a journalist profile to submit articles."
        )
        return redirect("home")

    article = get_object_or_404(
        Article,
        pk=article_id,
        journalist=journalist
    )

    if article.status not in ["draft", "changes_requested"]:
        messages.error(
            request,
            "This article cannot be submitted for review."
        )
        return redirect("article_list")

    article.status = "review"
    article.submitted_at = timezone.now()
    article.save()

    messages.success(
        request,
        "Your article has been submitted for review successfully."
    )

    return redirect("article_list")


@login_required
@require_POST
def article_assign_editor(request, article_id):

    try:
        journalist = request.user.journalist_profile
    except JournalistProfile.DoesNotExist:
        messages.error(
            request,
            "You must have a journalist profile to assign an editor."
        )
        return redirect("home")

    article = get_object_or_404(Article, pk=article_id)

    if not article.publisher_membership:
        messages.error(
            request,
            "Independent articles do not require an editor assignment."
        )
        return redirect("article_list")

    publisher = article.publisher_membership.publisher

    admin_membership = PublisherMembership.objects.filter(
        journalist=journalist,
        publisher=publisher,
        role="admin",
        status="active"
    ).first()

    if not admin_membership or not admin_membership.can_manage_members():
        messages.error(
            request,
            "You do not have permission to assign an editor."
        )
        return redirect("article_list")

    if article.status != "review":
        messages.error(
            request,
            "An editor can only be assigned to an article under review."
        )
        return redirect("article_list")

    if article.editor:
        messages.error(
            request,
            "This article already has an assigned editor."
        )
        return redirect("article_list")

    editor_membership_id = request.POST.get("editor_membership")

    editor_membership = get_object_or_404(
        PublisherMembership,
        pk=editor_membership_id,
        publisher=publisher,
        role="editor",
        status="active"
    )
    
    if editor_membership.requests.filter(
        request_type="leave",
        status="pending"
    ).exists():
        messages.error(
            request,
            "You cannot assign an editor who has a pending request to leave."
        )
        return redirect("article_list")

    article.editor = editor_membership.journalist
    article.save()

    messages.success(
        request,
        "The editor has been assigned successfully."
    )

    return redirect("article_list")