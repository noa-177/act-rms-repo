from django.urls import path
from . import views

app_name = "topics"

urlpatterns = [
    path("",               views.topic_list,    name="list"),
    path("submit/",        views.submit_topic,  name="submit"),
    path("<int:pk>/",       views.topic_detail,  name="detail"),
    path("<int:pk>/review/", views.review_topic, name="review"),
]