from django.shortcuts import render, redirect, get_object_or_404
from .models import Category, Region, Article
from users.models import JournalistProfile
from .forms import ArticleForm
from django.contrib.auth.decorators import login_required
from django.contrib import messages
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
            journalist=journalist
        )

        if form.is_valid():

            article = form.save(commit=False)

            article.journalist = journalist
            article.editor = None
            article.status = "draft"

            article.save()

            messages.success(
                request,
                "Your article draft has been created successfully."
            )

            return redirect("article_list")

    else:

        form = ArticleForm(journalist=journalist)

    context = {
        "form": form,
    }

    return render(
        request,
        "content/articles/article_form.html",
        context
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