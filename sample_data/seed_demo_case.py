"""Idempotent demo seeder for CYRUS-DEMO-001 via the live CYRUS 2.0 FastAPI API."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List

import httpx

DEFAULT_API_URL = "http://127.0.0.1:8000"
BUNDLE_DIR = Path(__file__).resolve().parent / "CYRUS-DEMO-001"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def seed_demo_case(api_base: str = DEFAULT_API_URL, *, skip_pipeline: bool = False) -> Dict[str, Any]:
    manifest_path = BUNDLE_DIR / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(
            f"Missing {manifest_path}. Run sample_data/generate_demo_case.py first."
        )

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    v1 = f"{api_base.rstrip('/')}/api/v1"

    with httpx.Client(timeout=60.0) as client:
        # 1. Backend health check
        health = client.get(f"{api_base.rstrip('/')}/health")
        health.raise_for_status()
        print(f"[health] {health.json()}")

        # 2. Idempotent case lookup/creation
        cases_resp = client.get(f"{v1}/cases", params={"limit": 200})
        cases_resp.raise_for_status()
        existing_cases: List[Dict[str, Any]] = cases_resp.json()
        target_case = next(
            (c for c in existing_cases if c["case_number"] == manifest["case_number"]),
            None,
        )
        if target_case is None:
            create_resp = client.post(
                f"{v1}/cases",
                json={
                    "case_number": manifest["case_number"],
                    "title": manifest["title"],
                    "description": manifest["description"],
                    "lead_investigator": "Insp. Arvind Nair (Demo)",
                },
            )
            create_resp.raise_for_status()
            target_case = create_resp.json()
            print(f"[case] Created {target_case['case_number']} (id={target_case['id']})")
        else:
            print(f"[case] Reusing existing {target_case['case_number']} (id={target_case['id']})")

        case_id = target_case["id"]

        # 3. Idempotent evidence upload & SHA-256 verification
        ev_resp = client.get(f"{v1}/cases/{case_id}/evidence")
        ev_resp.raise_for_status()
        existing_ev: List[Dict[str, Any]] = ev_resp.json()
        by_sha = {ev["sha256_hash"]: ev for ev in existing_ev}
        by_name = {ev["original_filename"]: ev for ev in existing_ev}

        evidence_records: List[Dict[str, Any]] = []
        for entry in manifest["evidence_files"]:
            fname = entry["filename"]
            fpath = BUNDLE_DIR / fname
            local_sha = sha256_file(fpath)
            if local_sha != entry["sha256"]:
                raise RuntimeError(
                    f"Manifest checksum mismatch for {fname}: expected {entry['sha256']}, got {local_sha}"
                )

            matched = by_sha.get(local_sha) or by_name.get(fname)
            if matched is None:
                with fpath.open("rb") as fh:
                    up_resp = client.post(
                        f"{v1}/cases/{case_id}/evidence",
                        files={"file": (fname, fh, entry["mime_type"])},
                        data={
                            "uploaded_by": "cyrus_demo_seeder",
                            "notes": f"SYNTHETIC DEMO ARTIFACT: {fname}",
                        },
                    )
                up_resp.raise_for_status()
                matched = up_resp.json()
                print(f"[evidence] Uploaded {fname} -> {matched['evidence_number']}")
            else:
                print(f"[evidence] Reusing {fname} -> {matched['evidence_number']}")

            # Verify immutable SHA-256 integrity on server
            ver_resp = client.post(
                f"{v1}/evidence/{matched['id']}/verify-integrity",
                params={"actor": "cyrus_demo_seeder"},
            )
            ver_resp.raise_for_status()
            ver = ver_resp.json()
            if (
                ver["integrity_status"] != "VERIFIED"
                or not ver.get("is_intact")
                or ver["computed_sha256"] != local_sha
            ):
                raise RuntimeError(f"Integrity verification failed for {fname}: {ver}")
            evidence_records.append(matched)

        if skip_pipeline:
            return {"case": target_case, "evidence": evidence_records}

        # 4. Run full deterministic intelligence pipeline
        proc_resp = client.post(f"{v1}/cases/{case_id}/process-all", params={"actor": "cyrus_demo_seeder"})
        proc_resp.raise_for_status()
        proc_summary = proc_resp.json()
        print(f"[process-all] {len(proc_summary)} evidence item(s) processed")

        graph_resp = client.post(f"{v1}/cases/{case_id}/graph/build", params={"actor": "cyrus_demo_seeder"})
        graph_resp.raise_for_status()
        graph_summary = graph_resp.json()
        print(
            f"[graph] nodes={graph_summary.get('node_count')} edges={graph_summary.get('edge_count')} "
            f"(observed={graph_summary.get('observed_edge_count')}, inferred={graph_summary.get('inferred_edge_count')})"
        )

        anom_resp = client.post(f"{v1}/cases/{case_id}/analyze-anomalies", params={"actor": "cyrus_demo_seeder"})
        anom_resp.raise_for_status()
        anomalies = anom_resp.json()
        print(f"[anomalies] detected={len(anomalies)}")

        inv_resp = client.post(
            f"{v1}/cases/{case_id}/investigate",
            json={"actor": "cyrus_demo_seeder", "use_ollama": True},
        )
        inv_resp.raise_for_status()
        inv_data = inv_resp.json()
        print(
            f"[investigate] mode={inv_data.get('generation_mode')} observations={len(inv_data.get('observations', []))}"
        )

        reports_list = client.get(f"{v1}/cases/{case_id}/reports")
        reports_list.raise_for_status()
        existing_reports = reports_list.json()
        if not existing_reports:
            rep_resp = client.post(
                f"{v1}/cases/{case_id}/reports",
                json={
                    "title": f"{manifest['title']} — Forensic Intelligence Report",
                    "is_synthetic_demo": True,
                    "generated_by": "cyrus_demo_seeder",
                },
            )
            rep_resp.raise_for_status()
            report = rep_resp.json()
            print(
                f"[report] Generated {report['report_number']} "
                f"({report['pdf_size_bytes']} bytes, sha256={report['pdf_sha256']})"
            )
        else:
            print(f"[report] Existing reports count={len(existing_reports)}")

        return {
            "case_id": case_id,
            "case_number": target_case["case_number"],
            "evidence_count": len(evidence_records),
            "graph_summary": {
                "node_count": graph_summary.get("node_count"),
                "edge_count": graph_summary.get("edge_count"),
                "observed_edge_count": graph_summary.get("observed_edge_count"),
                "inferred_edge_count": graph_summary.get("inferred_edge_count"),
            },
            "anomalies_count": len(anomalies),
            "generation_mode": inv_data.get("generation_mode"),
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed CYRUS-DEMO-001 synthetic case idempotently.")
    parser.add_argument("--api-url", default=DEFAULT_API_URL, help="CYRUS 2.0 backend base URL")
    parser.add_argument("--skip-pipeline", action="store_true", help="Only create case and upload/verify files")
    args = parser.parse_args()
    result = seed_demo_case(args.api_url, skip_pipeline=args.skip_pipeline)
    print(json.dumps(result, indent=2))
