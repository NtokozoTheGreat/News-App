from django.shortcuts import render
from .models import Category
# Create your views here.


def category_list(request):
    
    categories = Category.objects.all().order_by("name")
    
    context = {
        "categories": categories,
    }
    
    return render(request, "content/categories/category_list.html", context)

