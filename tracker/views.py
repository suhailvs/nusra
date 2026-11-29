from pathlib import Path

from django.http import HttpResponse, JsonResponse
from django.urls import reverse
from django.shortcuts import render, redirect, get_object_or_404
from django.db import transaction
from .forms import CustomerForm, MedicineForm
from .models import Medicine


def service_worker(request):
    worker_path = Path(__file__).parent / "static" / "pwa" / "sw.js"
    response = HttpResponse(worker_path.read_text(), content_type="application/javascript")
    response["Service-Worker-Allowed"] = "/"
    response["Cache-Control"] = "no-cache"
    return response


def home(request):
    medicines = Medicine.objects.select_related("customer")
    return render(request, "tracker/home.html", {
        "medicines": medicines,
        "customer_form": CustomerForm(),
        "medicine_form": MedicineForm(),
    })


def add_customer(request):
    if request.method != "POST":
        return redirect("home")
    form = CustomerForm(request.POST)
    if form.is_valid():
        customer = form.save()
        return JsonResponse({"id": customer.pk, "name": customer.name, "phone": customer.phone})
    return JsonResponse({"errors": form.errors.get_json_data()}, status=400)


def add_medicine(request):
    if request.method == "GET":
        return render(request, "tracker/add_medicine.html", {
            "medicine_form": MedicineForm(),
            "customer_form": CustomerForm(),
        })
    names = request.POST.getlist("medicine_names") or [request.POST.get("name", "")]
    names = [name.strip() for name in names if name.strip()]
    if not names or not any(names):
        return JsonResponse({"errors": {"medicine_names": [{"message": "Add at least one medicine."}]}}, status=400)

    forms = []
    errors = {}
    for index, name in enumerate(names):
        data = request.POST.copy()
        data["name"] = name
        form = MedicineForm(data)
        forms.append(form)
        if not form.is_valid():
            for field, messages in form.errors.get_json_data().items():
                errors.setdefault(field if field == "customer" else f"medicine_{index}", []).extend(messages)
    if errors:
        return JsonResponse({"errors": errors}, status=400)

    with transaction.atomic():
        medicines = [form.save() for form in forms]
    return JsonResponse({"medicines": [{
        "id": medicine.pk,
        "name": medicine.name,
        "customer": medicine.customer.name,
        "phone": medicine.customer.phone,
        "delete_url": reverse("delete_medicine", args=[medicine.pk]),
    } for medicine in medicines]})


def delete_medicine(request, pk):
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)
    medicine = get_object_or_404(Medicine, pk=pk)
    medicine.delete()
    return JsonResponse({"deleted": True})
