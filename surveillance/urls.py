from django.urls import path

from . import views

urlpatterns = [
    # health worker
    path("worker/", views.worker_dashboard, name="worker_dashboard"),
    path("cases/new/", views.case_new, name="case_new"),
    path("cases/extract/", views.case_extract, name="case_extract"),
    path("cases/", views.case_list, name="case_list"),
    # health officer
    path("officer/", views.officer_dashboard, name="officer_dashboard"),
    path("officer/review/", views.review_queue, name="review_queue"),
    path("officer/review/<int:pk>/", views.case_review, name="case_review"),
    path("alerts/", views.alert_list, name="alert_list"),
    path("alerts/<int:pk>/", views.alert_detail, name="alert_detail"),
    path("detection/run/", views.run_detection_view, name="run_detection"),
    # water testing officer
    path("tester/", views.tester_dashboard, name="tester_dashboard"),
    path("tester/investigation/<int:pk>/sample/", views.mark_sample_collected, name="mark_sample_collected"),
    path("tests/new/", views.watertest_new, name="watertest_new"),
    # admin
    path("admin-panel/", views.admin_dashboard, name="admin_dashboard"),
    path("admin-panel/demo/outbreak/", views.demo_outbreak, name="demo_outbreak"),
    path("admin-panel/demo/reset/", views.demo_reset, name="demo_reset"),
]
