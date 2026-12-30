"""Control and procedure ids, field limits, and the system's control set."""

import pytest

from tests.payloads import control_row, poam_row

CONTROLS = "/api/systems/1/controls"
POAMS = "/api/systems/1/poams"


@pytest.mark.parametrize("acronym", ["AC-2", "AC-2(1)", "SI-4(11)", "SC-28", "S-23"])
def test_the_specs_control_ids_are_accepted(client, headers, conforms, acronym):
    resp = client.put(CONTROLS, json=[control_row(acronym)], headers=headers)
    conforms("updateControlBySystemId", resp.json())
    assert resp.json()["data"][0]["success"] is True
    got = client.get(CONTROLS, params={"acronyms": acronym}, headers=headers).json()["data"]
    assert [row["acronym"] for row in got] == [acronym]


@pytest.mark.parametrize(
    "acronym", ["AC-02", "AC-02.01", "AC-2.1", "ac-2", "AC-2 (1)", "AC-2(01)", "AC-2(a)", "AC2", ""]
)
def test_any_other_control_id_fails_its_row(client, headers, conforms, acronym):
    resp = client.put(CONTROLS, json=[control_row(acronym), control_row("AC-3")], headers=headers)
    assert resp.status_code == 200, resp.text
    conforms("updateControlBySystemId", resp.json())
    bad, good = resp.json()["data"]
    assert good["success"] is True
    assert bad["success"] is False
    assert "is not a control acronym" in bad["errors"][0]
    stored = client.get(CONTROLS, headers=headers).json()["data"]
    assert [row["acronym"] for row in stored] == ["AC-3"]


@pytest.mark.parametrize("field, value", [("slcmFrequency", "Yearly"), ("slcmMethod", "Auto")])
def test_slcm_enums_reject_the_batch(client, headers, field, value):
    resp = client.put(CONTROLS, json=[control_row("AC-2", **{field: value})], headers=headers)
    assert resp.status_code == 400
    assert field in resp.json()["meta"]["errorMessage"]


def test_common_control_provider_enum_rejects_the_batch(client, headers):
    row = control_row(
        "AC-2", implementationStatus="Manually Inherited", commonControlProvider="CSP"
    )
    assert client.put(CONTROLS, json=[row], headers=headers).status_code == 400


@pytest.mark.parametrize("status", ["Planned", "Implemented", "Manually Inherited"])
@pytest.mark.parametrize("blank", [None, "", "  "])
def test_every_slcm_field_is_required(client, headers, status, blank):
    slcm = [f for f in control_row("AC-2") if f.startswith("slcm")]
    assert len(slcm) == 6
    free_text = [f for f in slcm if f not in {"slcmFrequency", "slcmMethod"}]
    fields = slcm if blank is None else free_text
    for field in fields:
        row = control_row(
            "AC-2", implementationStatus=status, commonControlProvider="DoD", **{field: blank}
        )
        (result,) = client.put(CONTROLS, json=[row], headers=headers).json()["data"]
        assert result["errors"] == [f"{field}: required when implementationStatus is {status}"]


@pytest.mark.parametrize(
    "field",
    [
        "responsibleEntities",
        "implementationNarrative",
        "slcmCriticality",
        "slcmReporting",
        "slcmTracking",
        "slcmComments",
    ],
)
def test_text_over_2000_characters_fails_the_row(client, headers, conforms, field):
    at_limit = client.put(
        CONTROLS, json=[control_row("AC-2", **{field: "x" * 2000})], headers=headers
    )
    assert at_limit.json()["data"][0]["success"] is True
    over = client.put(CONTROLS, json=[control_row("AC-2", **{field: "x" * 2001})], headers=headers)
    conforms("updateControlBySystemId", over.json())
    assert over.json()["data"][0]["errors"] == [f"{field}: exceeds the 2,000 character limit"]
    (stored,) = client.get(CONTROLS, headers=headers).json()["data"]
    assert len(stored[field]) == 2000


def test_a_defined_control_set_is_listed_and_enforced(client, headers, read_headers, conforms):
    seeded = client.post("/_admin/systems/1/controls", json=["AC-2", "AC-2(1)"])
    assert seeded.json() == {"status": "ok", "controls": 2}
    listed = client.get(CONTROLS, headers=read_headers)
    conforms("getSystemControls", listed.json())
    assert [row["acronym"] for row in listed.json()["data"]] == ["AC-2", "AC-2(1)"]

    rows = client.put(
        CONTROLS, json=[control_row("AC-2(1)"), control_row("AC-3")], headers=headers
    ).json()["data"]
    assert [row["success"] for row in rows] == [True, False]
    assert rows[1]["errors"] == ["acronym: AC-3 does not exist in system 1"]

    poams = client.post(
        POAMS,
        json=[poam_row(controlAcronym="AC-2"), poam_row(controlAcronym="AC-3")],
        headers=headers,
    ).json()["data"]
    assert [row["success"] for row in poams] == [True, False]

    client.post("/_admin/reset")
    assert client.get(CONTROLS, headers=read_headers).json()["data"] == []


def test_admin_seeding_rejects_malformed_ids(client):
    assert client.post("/_admin/systems/1/controls", json=["AC-02"]).status_code == 422
    procedures = "/_admin/systems/1/assessment-procedures"
    assert client.post(procedures, json={"AC-02.1": "000015"}).status_code == 422


def test_poam_ids_are_checked_on_post_and_put(client, headers, conforms):
    resp = client.post(
        POAMS,
        json=[
            poam_row(externalUid="ok", controlAcronym="AC-2(1)", assessmentProcedure="AC-2(1).1"),
            poam_row(externalUid="bad", controlAcronym="ac-02.01", assessmentProcedure="SCAN-101"),
            poam_row(externalUid="system-level"),
        ],
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    conforms("addPoamBySystemId", resp.json())
    ok, bad, system_level = resp.json()["data"]
    assert ok["success"] is True and system_level["success"] is True
    assert bad["success"] is False and bad["externalUid"] == "bad"
    assert [e.split(":")[0] for e in bad["errors"]] == ["controlAcronym", "assessmentProcedure"]

    stored = client.get(f"{POAMS}?systemOnly=false", headers=headers).json()["data"]
    assert [p["externalUid"] for p in stored] == ["ok", "system-level"]
    update = poam_row(
        poamId=ok["poamId"], displayPoamId=stored[0]["displayPoamId"], controlAcronym="AC-02.01"
    )
    put = client.put(POAMS, json=[update], headers=headers)
    assert put.json()["data"][0]["success"] is False
    after = client.get(f"{POAMS}/{ok['poamId']}", headers=headers).json()["data"]
    assert after["controlAcronym"] == "AC-2(1)"
