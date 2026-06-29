from django.urls import path
from . import views

app_name = "corrections"

urlpatterns = [
    path("proposal/<int:proposal_pk>/", views.correction_list, name="list"),
    path("item/<int:item_pk>/respond/", views.respond_to_item, name="respond"),
    path("item/<int:item_pk>/verify/",  views.verify_item,     name="verify"),
]