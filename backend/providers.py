"""Bounded provider HTTP calls. Credentials are supplied by the backend environment."""
import os
import re
import httpx

CLAY_ROUTINE = "function:t_0tnwlsiWa5yCDRDZUoy"
KEYS = {"apollo": "APOLLO_API_KEY", "clay": "CLAY_API_KEY"}

class ProviderError(Exception):
    pass


def request(provider, method, path, body=None):
    key = os.environ.get(KEYS[provider])
    if not key:
        raise ProviderError("Provider credential unavailable")
    base, header = {"apollo": ("https://api.apollo.io/api/v1", "X-Api-Key"),
                    "clay": ("https://api.clay.com/public/v0", "clay-api-key")}[provider]
    try:
        with httpx.Client(timeout=20, follow_redirects=False) as client:
            response = client.request(method, base + path, headers={header: key}, json=body)
        if response.status_code not in (200, 201, 202):
            raise ProviderError(f"Provider returned HTTP {response.status_code}")
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError()
        return data
    except (httpx.HTTPError, ValueError):
        raise ProviderError("Provider transport or response unavailable") from None


def domain(value):
    value = (value or "").lower().strip()
    if not re.fullmatch(r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", value):
        raise ValueError("A company hostname is required")
    return value


def discover(name, location, limit):
    filters = {"q_organization_name": name, "page": 1, "per_page": limit}
    if location:
        filters["organization_locations"] = [location]
    data = request("apollo", "POST", "/mixed_companies/search", filters)
    rows = data.get("organizations")
    if not isinstance(rows, list):
        raise ProviderError("Apollo organization results unavailable")
    results = []
    for row in rows[:limit]:
        if not isinstance(row, dict) or not row.get("id") or not row.get("name"):
            continue
        facts = {k: row[k] for k in ("name", "primary_domain", "industry", "estimated_num_employees") if row.get(k) is not None}
        results.append((str(row["id"]), facts))
    return results


def start_clay(host):
    host = domain(host)
    routine = os.environ.get("CLAY_COMPANY_ROUTINE_ID", CLAY_ROUTINE)
    if not re.fullmatch(r"[A-Za-z0-9_:-]{1,200}", routine):
        raise ProviderError("Invalid Clay routine configuration")
    data = request("clay", "POST", f"/routines/{routine}/run", {"items": [{"id": host, "inputs": {"Company Identifier": host}}]})
    run = data.get("routine_run_id")
    if not isinstance(run, str) or not re.fullmatch(r"[A-Za-z0-9_:-]{1,200}", run):
        raise ProviderError("Provider did not supply a valid run reference")
    return run


def clay_result(run, host):
    if not re.fullmatch(r"[A-Za-z0-9_:-]{1,200}", run):
        raise ValueError("Invalid run reference")
    data = request("clay", "GET", f"/routines/run/{run}/results")
    if data.get("status") == "in_progress":
        return None
    if data.get("status") != "complete":
        raise ProviderError("Clay run failed or returned an unrecognized status")
    rows = data.get("data", [])
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict) or rows[0].get("status") != "complete":
        raise ProviderError("Clay enrichment row unavailable")
    result = rows[0].get("result")
    if not isinstance(result, dict) or not isinstance(result.get("Enrich Company"), dict):
        raise ProviderError("Clay company result unavailable")
    company = result["Enrich Company"]
    fields = {k: company[k] for k in ("name", "domain", "industry", "employee_count", "size", "annual_revenue", "country", "founded") if company.get(k) is not None}
    if fields and (not isinstance(fields.get("domain"), str) or fields["domain"].lower() != host):
        raise ProviderError("Clay company domain did not match the requested account")
    return fields
