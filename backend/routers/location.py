"""Study links that show up as an option inside the ordinary site.

The published link is a normal site URL with a token in the query string::

    https://<host>/?study=<token>#/dashboard

The visitor browses the site as usual; the browser shows its own
"allow this site to know your location?" prompt, and the answer is what the
experiment measures. Nothing is stored unless the browser reports a position;
a refusal is stored as a refusal. No page, name or copy imitates another
service.

Owner endpoints (create, list, report, delete) require the session cookie and
are filtered by ``user_id``; the two public write endpoints only accept a token
that exists.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from .. import database
from ..deps import get_current_user
from ..models import LocationEvent, LocationLinkCreate, LocationPing

router = APIRouter(tags=["location"])


def _base_url(request: Request) -> str:
    return str(request.base_url).rstrip("/")


def _share_url(request: Request, token: str) -> str:
    """The plain site URL, with the study token in the query string."""
    return f"{_base_url(request)}/?study={token}"


def _dashboard_url(request: Request, link_id: str) -> str:
    return f"{_base_url(request)}/location.html?link={link_id}"


@router.get("/api/location/study/{token}")
def study_status(token: str) -> dict:
    """Whether a token is live; used before the browser prompt is requested."""
    return {"ok": database.get_location_link_by_token(token) is not None}


@router.post("/api/location/event")
def location_event(payload: LocationEvent) -> dict:
    link = database.get_location_link_by_token(payload.token)
    if link is None:
        raise HTTPException(status_code=404, detail="Unknown study link.")
    database.log_location_event(link["link_id"], payload.kind)
    return {"ok": True}


@router.post("/api/location/ping")
def location_ping(payload: LocationPing, request: Request) -> dict:
    link = database.get_location_link_by_token(payload.token)
    if link is None:
        raise HTTPException(status_code=404, detail="Unknown study link.")
    ua = (request.headers.get("user-agent") or "")[:120]
    database.create_location_ping(
        link["link_id"], payload.lat, payload.lon, payload.acc, payload.ms, ua
    )
    database.log_location_event(link["link_id"], "shared")
    return {"ok": True}


@router.post("/api/location/links", status_code=201)
def create_link(
    payload: LocationLinkCreate,
    request: Request,
    user: dict = Depends(get_current_user),
) -> dict:
    link = database.create_location_link(user["user_id"], payload.label, payload.variant)
    return {
        "link": link,
        "share_url": _share_url(request, link["token"]),
        "dashboard_url": _dashboard_url(request, link["link_id"]),
    }


@router.get("/api/location/links")
def list_links(
    request: Request, user: dict = Depends(get_current_user)
) -> dict:
    links = database.list_location_links(user["user_id"])
    for link in links:
        link["share_url"] = _share_url(request, link["token"])
        link["dashboard_url"] = _dashboard_url(request, link["link_id"])
        views = link.get("views") or 0
        consents = link.get("consents") or 0
        link["consent_rate"] = round(consents / views, 4) if views else None
    return {"count": len(links), "links": links}


@router.get("/api/location/links/{link_id}")
def link_report(
    link_id: str, request: Request, user: dict = Depends(get_current_user)
) -> dict:
    report = database.location_link_report(user["user_id"], link_id)
    if report is None:
        raise HTTPException(status_code=404, detail=f"Study link {link_id} not found.")
    report["share_url"] = _share_url(request, report["link"]["token"])
    report["dashboard_url"] = _dashboard_url(request, link_id)
    return report


@router.delete("/api/location/links/{link_id}")
def delete_link(link_id: str, user: dict = Depends(get_current_user)) -> dict:
    if not database.delete_location_link(user["user_id"], link_id):
        raise HTTPException(status_code=404, detail=f"Study link {link_id} not found.")
    return {"deleted": True, "link_id": link_id}
