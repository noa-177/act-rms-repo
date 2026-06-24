from django.urls import path
from . import views

app_name = "defense"

urlpatterns = [
    # Defense List
    path("",
         views.defense_list,
         name="defense_list"),

    # Proposal Defense
    path("proposal/schedule/<int:proposal_pk>/",
         views.schedule_proposal_defense,
         name="schedule_proposal_defense"),

    path("proposal/<int:pk>/",
         views.proposal_defense_detail,
         name="proposal_defense_detail"),

    path("proposal/<int:pk>/result/",
         views.record_proposal_defense_result,
         name="record_proposal_result"),

    # Final Defense
    path("final/schedule/<int:thesis_pk>/",
         views.schedule_final_defense,
         name="schedule_final_defense"),

    path("final/<int:pk>/",
         views.final_defense_detail,
         name="final_defense_detail"),

    path("final/<int:pk>/result/",
         views.record_final_defense_result,
         name="record_final_result"),

    path("final/<int:pk>/correction/",
         views.submit_defense_correction,
         name="submit_correction"),

    path("final/<int:pk>/approve-correction/",
         views.approve_correction,
         name="approve_correction"),
]