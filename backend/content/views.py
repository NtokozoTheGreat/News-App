from django.shortcuts import render
from .models import Category, Region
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

def 