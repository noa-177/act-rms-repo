from django.urls import path
from . import views

app_name = "defense"

urlpatterns = [
    path("",                                    views.defense_list,                  name="defense_list"),
    # Scheduling
    path("schedule/proposal/<int:proposal_pk>/", views.schedule_proposal_defense,    name="schedule_proposal"),
    path("schedule/final/<int:thesis_pk>/",      views.schedule_final_defense,       name="schedule_final"),
    # Detail pages
    path("<int:pk>/",                            views.defense_detail,               name="defense_detail"),
    path("final/<int:pk>/",                      views.final_defense_detail,         name="final_defense_detail"),
    # Results
    path("<int:pk>/result/",                     views.record_proposal_defense_result, name="record_result"),
    path("final/<int:pk>/result/",               views.record_final_defense_result,  name="record_final_result"),
    # Scoring
    path("<int:pk>/score/<str:defense_type>/",   views.score_defense,                name="score_defense"),
    # Corrections
    path("final/<int:pk>/correction/",           views.submit_defense_correction,    name="submit_correction"),
    path("final/<int:pk>/approve-correction/",   views.approve_defense_correction,   name="approve_correction"),
    # Criteria management
    path("criteria/",                            views.manage_criteria,              name="manage_criteria"),
    path("criteria/new/",                        views.edit_criterion,               name="create_criterion"),
    path("criteria/<int:pk>/edit/",              views.edit_criterion,               name="edit_criterion"),
]