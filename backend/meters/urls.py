from django.urls import path
from . import views

app_name = "meters"

urlpatterns = [
    path("", views.WaterMeterListView.as_view(), name="list"),
    path("add/", views.WaterMeterCreateView.as_view(), name="add"),
    path("<int:pk>/", views.WaterMeterDetailView.as_view(), name="detail"),
    path("<int:pk>/replace/", views.meter_replace_view, name="replace"),
    path("readings/", views.MeterReadingListView.as_view(), name="reading_list"),
    path("readings/submit/", views.submit_reading_view, name="reading_submit"),
    path("readings/<int:pk>/approve/", views.approve_reading_view, name="reading_approve"),
    path("readings/<int:pk>/reject/", views.reject_reading_view, name="reading_reject"),
]
