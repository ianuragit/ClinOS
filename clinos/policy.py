from functools import wraps

from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.contrib.auth.views import redirect_to_login
from django.dispatch import receiver
from django.http import JsonResponse
from django.shortcuts import render
from django.utils.cache import add_never_cache_headers

from .models import Audit


class PrivateResponses:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        add_never_cache_headers(response)
        response["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        )
        return response


def audit(user, action, target=None):
    assignment = getattr(user, "assignment", None)
    Audit.objects.create(
        actor=user,
        facility=assignment.facility if assignment else None,
        action=action,
        target=target,
    )


@receiver(user_logged_in)
def signed_in(sender, user, **kwargs):
    audit(user, "login")


@receiver(user_logged_out)
def signed_out(sender, user, **kwargs):
    if user:
        audit(user, "logout")


def error(request, status):
    if request.path.startswith("/fhir/"):
        return JsonResponse(
            {
                "resourceType": "OperationOutcome",
                "issue": [
                    {
                        "severity": "error",
                        "code": {401: "login", 403: "forbidden", 404: "not-found"}.get(
                            status, "processing"
                        ),
                    }
                ],
            },
            status=status,
            content_type="application/fhir+json",
        )
    if request.path.startswith("/api/"):
        return JsonResponse({"error": status}, status=status)
    return render(request, "error.html", {"status": status}, status=status)


def allowed(*roles):
    def protect(view):
        @wraps(view)
        def scoped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return (
                    error(request, 401)
                    if request.path.startswith(("/api/", "/fhir/"))
                    else redirect_to_login("/")
                )
            assignment = getattr(request.user, "assignment", None)
            if not assignment or assignment.role not in roles:
                audit(request.user, "denied." + view.__name__)
                return error(request, 403)
            request.facility = assignment.facility
            request.role = assignment.role
            return view(request, *args, **kwargs)

        return scoped

    return protect
