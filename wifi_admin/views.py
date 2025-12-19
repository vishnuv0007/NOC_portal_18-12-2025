from django.shortcuts import render
from django.http import HttpResponse
from . import forms
from .models import circles, ba, vyos

# Create your views here.
def wifi_admin_page(request):
    return render (request,'wifi_admin/base_wifi_admin.html')

def circle_add(request):
    if request.method == "POST":
        form = forms.CircleForm(request.POST)
        if form.is_valid():
            form.save()

    else:
        form = forms.CircleForm()

    all_circles = circles.objects.all()
    return render (request, 'wifi_admin/add_circles.html',{'form':form, 'all_circles':all_circles})

def ba_add(request):
    if request.method == "POST":
        form = forms.baForm(request.POST)
        if form.is_valid():
            form.save()

    else:
        form = forms.baForm()

    all_BAs = ba.objects.all()
    return render (request, 'wifi_admin/add_bas.html',{'form':form, 'all_BAs':all_BAs})

def vyos_add(request):
    if request.method == "POST":
        form = forms.vyosForm(request.POST)
        if form.is_valid():
            form.save()

    else:
        form = forms.vyosForm()

    all_vyos = vyos.objects.all()
    return render (request, 'wifi_admin/add_vyos.html',{'form':form, 'all_vyos':all_vyos})

