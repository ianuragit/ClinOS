from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views, workflow, worklist
from .models import Encounter, Observation, Patient

urlpatterns = [
    path("login/", LoginView.as_view(template_name="login.html"), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("", views.home, name="home"),
    path("patients/new/", views.register, name="register"),
    path("patients/<uuid:pk>/", views.profile, name="profile"),
    path("patients/<uuid:pk>/encounters/new/", views.encounter, name="visit"),
    path("worklist/", worklist.inbox, name="worklist"),
    path("documents/<uuid:pk>/download/", worklist.document, name="download"),
    path("encounters/<uuid:pk>/summary/", worklist.summary, name="summary"),
    path("encounters/<uuid:pk>/work/<slug:action>/", worklist.change, name="work"),
    path(
        "encounters/<uuid:pk>/work/<slug:action>/<uuid:target>/",
        worklist.change,
        name="update_work",
    ),
    path("schedule/", workflow.schedule, name="schedule"),
    path("patients/<uuid:pk>/book/", workflow.booking, name="book"),
    path(
        "appointments/<uuid:pk>/<slug:action>/",
        workflow.appointment,
        name="appointment",
    ),
    path("encounters/<uuid:pk>/", workflow.chart, name="chart"),
    path("encounters/<uuid:pk>/history/<slug:kind>/", workflow.entry, name="entry"),
    path(
        "encounters/<uuid:pk>/history/<slug:kind>/<uuid:target>/<slug:action>/",
        workflow.entry,
        name="transition",
    ),
    path(
        "encounters/<uuid:pk>/observations/<uuid:target>/<slug:action>/",
        workflow.correction,
        name="correction",
    ),
    path("encounters/<uuid:pk>/<slug:action>/", workflow.write, name="write"),
    path("fhir/r4/metadata", views.metadata),
]
for model in (Patient, Encounter, Observation):
    urlpatterns.extend(
        [
            path(
                f"api/v1/{model.__name__.lower()}s/<uuid:pk>/",
                views.detail,
                {"model": model, "channel": "api"},
            ),
            path(
                f"fhir/r4/{model.__name__}/<uuid:pk>",
                views.detail,
                {"model": model, "channel": "fhir"},
            ),
        ]
    )

for kind in views.exchange.ADAPTERS:
    urlpatterns.append(
        path(f"fhir/r4/{kind}/<uuid:pk>", views.exchange_read, {"kind": kind})
    )
