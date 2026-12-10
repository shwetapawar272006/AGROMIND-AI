import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def _login(email: str, password: str = "AgroDemo@2026") -> str:
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def test_central_decision_engine_and_agronomy():
    tok = _login("farmer1@agromind.in")
    headers = {"Authorization": f"Bearer {tok}"}

    # Central AgroMind Decision Engine
    res = client.post(
        "/api/decision-engine/plan",
        json={
            "prompt": "I own two acres of land. I have limited water and a budget of ₹40,000. I want to grow something profitable.",
            "season": "kharif",
        },
        headers=headers,
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["recommended_crop"]
    assert data["primary_plan"]["estimated_expenses_inr"] > 0
    assert len(data["alternative_crops"]) >= 1

    # Crop Recommendation ML
    crec = client.post(
        "/api/crops/recommend",
        json={"nitrogen": 90, "phosphorus": 42, "potassium": 43, "ph": 6.5, "rainfall": 140, "temperature": 26, "humidity": 72},
        headers=headers,
    )
    assert crec.status_code == 200
    assert len(crec.json()["top_recommendations"]) == 5

    # Yield Prediction ML
    yp = client.post(
        "/api/yield/predict",
        json={"state": "Karnataka", "district": "Mandya", "season": "Kharif", "crop": "Maize", "area_acres": 2.0},
        headers=headers,
    )
    assert yp.status_code == 200
    assert yp.json()["total_estimated_production_quintals"] > 0

    # Profit Simulator
    sim = client.post("/api/finance/simulate", json={"area_acres": 2.0, "crops": ["Groundnut", "Maize", "Tomato", "Onion"]})
    assert sim.status_code == 200
    assert len(sim.json()["comparisons"]) == 4


def test_soil_lab_qr_otp_tracking_report_workflow():
    from uuid import uuid4
    from datetime import datetime, timedelta, timezone
    from app.database.session import SessionLocal
    from app.models.models import AuditLog, CropRecommendation, Field, Notification, SoilBooking, SoilReport, SoilSample, User
    from app.core.config import settings

    farmer_token = _login("farmer1@agromind.in")
    lab_token = _login("lab1@agromind.in")
    farmer_headers = {"Authorization": f"Bearer {farmer_token}"}
    lab_headers = {"Authorization": f"Bearer {lab_token}"}
    fields = client.get("/api/fields", headers=farmer_headers).json()
    field_snapshot = fields[0].copy()
    lab = client.get("/api/soil/labs/nearby?lat=12.52&lon=76.89").json()["labs"][0]
    email = f"collector-{uuid4().hex}@example.org"
    agent_register = client.post("/api/auth/register", json={"email": email, "full_name": "Test Soil Collector", "password": "Collector-test-42", "role": "collection_agent"})
    assert agent_register.status_code == 201, agent_register.text
    agent_headers = {"Authorization": f"Bearer {agent_register.json()['access_token']}"}
    agent_id = agent_register.json()["user"]["id"]
    intruder_register = client.post("/api/auth/register", json={"email": f"unassigned-{uuid4().hex}@example.org", "full_name": "Unassigned Collector", "password": "Collector-test-42", "role": "collection_agent"})
    assert intruder_register.status_code == 201
    intruder_headers = {"Authorization": f"Bearer {intruder_register.json()['access_token']}"}
    intruder_id = intruder_register.json()["user"]["id"]

    booking_response = client.post("/api/soil/bookings", json={"field_id": fields[0]["id"], "lab_id": lab["lab_id"]}, headers=farmer_headers)
    assert booking_response.status_code == 201, booking_response.text
    booking = booking_response.json()
    assert booking["status"] == "Booked" and booking["sample_tag"].startswith("SMP-")
    farmer_listing = client.get("/api/soil/bookings", headers=farmer_headers).json()[0]
    assert "otp_code" not in farmer_listing and "qr_payload" not in farmer_listing
    assert farmer_listing["qr_image_data"].startswith("data:image/png;base64,")
    assert client.post("/api/soil/bookings/scan", json={"qr_payload": "AGROMIND-SOIL:forged"}, headers=agent_headers).status_code == 404

    assigned = client.post(f"/api/soil/bookings/{booking['id']}/assign-agent", json={"agent_id": agent_id}, headers=lab_headers)
    assert assigned.status_code == 200 and assigned.json()["status"] == "Agent Assigned"
    assert client.post("/api/soil/bookings/scan", json={"qr_payload": booking["qr_payload"]}, headers=intruder_headers).status_code == 403
    scan = client.post("/api/soil/bookings/scan", json={"qr_payload": booking["qr_payload"]}, headers=agent_headers)
    assert scan.status_code == 200 and scan.json()["sample_tag"] == booking["sample_tag"]
    too_far = client.post(f"/api/soil/bookings/{booking['id']}/verify-qr-otp", json={"qr_payload": booking["qr_payload"], "otp_code": booking["otp_code"], "latitude": 0, "longitude": 0}, headers=agent_headers)
    assert too_far.status_code == 422
    nearby_location = {"latitude": field_snapshot["latitude"], "longitude": field_snapshot["longitude"]}
    assert client.post(f"/api/soil/bookings/{booking['id']}/verify-qr-otp", json={"qr_payload": booking["qr_payload"], "otp_code": "000000", **nearby_location}, headers=agent_headers).status_code == 400
    collected = client.post(f"/api/soil/bookings/{booking['id']}/verify-qr-otp", json={"qr_payload": booking["qr_payload"], "otp_code": booking["otp_code"], **nearby_location, "depth_cm": 15}, headers=agent_headers)
    assert collected.status_code == 200, collected.text
    assert collected.json()["status"] == "Sample Collected"
    assert client.post(f"/api/soil/bookings/{booking['id']}/verify-qr-otp", json={"qr_payload": booking["qr_payload"], "otp_code": booking["otp_code"], **nearby_location}, headers=agent_headers).status_code == 409
    assert client.post(f"/api/soil/bookings/{booking['id']}/status?status_value=Testing%20in%20Progress", headers=lab_headers).status_code == 409
    assert client.post(f"/api/soil/bookings/{booking['id']}/status?status_value=In%20Transit", headers=agent_headers).status_code == 200
    assert client.post(f"/api/soil/bookings/{booking['id']}/status?status_value=Received%20by%20Lab", headers=lab_headers).status_code == 200
    assert client.post(f"/api/soil/bookings/{booking['id']}/status?status_value=Testing%20in%20Progress", headers=lab_headers).status_code == 200
    measurements = {"nitrogen": 230, "phosphorus": 29, "potassium": 182, "ph": 6.6, "organic_carbon": 0.65, "electrical_conductivity": 0.34, "moisture_pct": 21, "zinc_ppm": 0.85, "iron_ppm": 4.6}
    generated = client.post(f"/api/soil/bookings/{booking['id']}/report", json=measurements, headers=lab_headers)
    assert generated.status_code == 200, generated.text
    assert generated.json()["pdf_url"].endswith("/pdf")
    assert client.get(generated.json()["pdf_url"], headers=farmer_headers).content.startswith(b"%PDF-")
    assert generated.json()["data_source_type"] == "Laboratory-Verified Data"
    assert "fertilizer_recommendations" in generated.json()
    report_id = generated.json()["report_id"]
    other_farmer = {"Authorization": f"Bearer {_login('farmer2@agromind.in')}"}
    assert client.get(f"/api/soil/fields/{fields[0]['id']}/evolution", headers=other_farmer).status_code == 404
    attachment = client.post(f"/api/soil/reports/{report_id}/attachment", files={"file": ("lab-attachment.pdf", b"%PDF-1.4\nSoil laboratory attachment\n%%EOF", "application/pdf")}, headers=lab_headers)
    assert attachment.status_code == 201, attachment.text
    assert client.get(attachment.json()["download_url"], headers=farmer_headers).content.startswith(b"%PDF-")
    assert client.get(generated.json()["pdf_url"], headers=other_farmer).status_code == 404
    assert client.get(attachment.json()["download_url"], headers=other_farmer).status_code == 404
    final = client.get("/api/soil/bookings", headers=farmer_headers).json()
    record = next(item for item in final if item["id"] == booking["id"])
    assert record["status"] == "Report Generated"
    assert record["collection_location"]["latitude"] == field_snapshot["latitude"]
    assert record["soil_report"]["nitrogen"] == measurements["nitrogen"]
    assert [h["status"] for h in record["status_history"]] == ["Booked", "Agent Assigned", "Sample Collected", "In Transit", "Received by Lab", "Testing in Progress", "Report Generated"]
    assert client.get(f"/api/soil/fields/{fields[0]['id']}/evolution", headers=farmer_headers).status_code == 200

    # Expired tokens are rejected against persistent booking state.
    expiring = client.post("/api/soil/bookings", json={"field_id": fields[0]["id"], "lab_id": lab["lab_id"]}, headers=farmer_headers).json()
    session = SessionLocal()
    try:
        row = session.query(SoilBooking).filter(SoilBooking.id == expiring["id"]).first()
        row.otp_expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        session.commit()
    finally:
        session.close()
    expired_scan = client.post("/api/soil/bookings/scan", json={"qr_payload": expiring["qr_payload"]}, headers=lab_headers)
    assert expired_scan.status_code == 410

    # Keep integration checks from leaving synthetic bookings/reports in the user's demo DB.
    session = SessionLocal()
    try:
        ids = [booking["id"], expiring["id"]]
        reports = session.query(SoilReport).filter(SoilReport.booking_id.in_(ids)).all()
        report_ids = [report.id for report in reports]
        for report in reports:
            if report.pdf_path:
                Path(report.pdf_path).unlink(missing_ok=True)
            if report.lab_attachment_path:
                Path(report.lab_attachment_path).unlink(missing_ok=True)
            session.delete(report)
        samples = session.query(SoilSample).filter(SoilSample.booking_id.in_(ids)).all()
        tags = [sample.sample_tag for sample in samples]
        # Booking deletion cascades its sample row; avoid issuing duplicate deletes.
        bookings = session.query(SoilBooking).filter(SoilBooking.id.in_(ids)).all()
        for row in bookings:
            session.delete(row)
        recommendations = session.query(CropRecommendation).filter(CropRecommendation.farmer_id == field_snapshot["farmer_id"]).all()
        for recommendation in recommendations:
            if (recommendation.input_features or {}).get("soil_booking_id") in ids:
                session.delete(recommendation)
        for tag in tags:
            (settings.REPORTS_DIR.parent / "private_soil_qr" / f"{tag}.png").unlink(missing_ok=True)
        notifications = session.query(Notification).filter(Notification.category == "soil_report").all()
        notification_ids = [notification.id for notification in notifications if (notification.meta or {}).get("booking_id") in ids]
        if notification_ids:
            session.query(Notification).filter(Notification.id.in_(notification_ids)).delete(synchronize_session=False)
        session.query(AuditLog).filter(AuditLog.resource.in_([f"soil_booking:{i}" for i in ids])).delete(synchronize_session=False)
        session.query(AuditLog).filter(AuditLog.resource.in_([f"soil_report:{i}" for i in report_ids])).delete(synchronize_session=False)
        session.query(AuditLog).filter(AuditLog.resource.in_([f"user:{agent_id}", f"user:{intruder_id}"])).delete(synchronize_session=False)
        session.query(User).filter(User.id.in_([agent_id, intruder_id])).delete(synchronize_session=False)
        field = session.query(Field).filter(Field.id == field_snapshot["id"]).first()
        if field:
            for key in ("latest_n", "latest_p", "latest_k", "latest_ph", "latest_oc", "soil_data_source"):
                setattr(field, key, field_snapshot.get(key))
        session.commit()
    finally:
        session.close()

def test_disease_and_pest_cnn_inference():
    f_tok = _login("farmer1@agromind.in")
    headers = {"Authorization": f"Bearer {f_tok}"}

    root = Path(__file__).resolve().parents[1]
    leaf_img = next((root / "datasets" / "raw" / "plant_disease" / "PlantDoc" / "test").rglob("*.jpg"))
    with leaf_img.open("rb") as f:
        d_res = client.post("/api/disease/detect", files={"image": ("leaf.jpg", f, "image/jpeg")}, headers=headers)
    assert d_res.status_code == 200, d_res.text
    assert d_res.json()["heatmap_url"].startswith("/uploads/heatmaps/")

    pest_img = next((root / "datasets" / "raw" / "pest_detection" / "Pests_Classification" / "test").rglob("*.jpg"))
    with pest_img.open("rb") as f:
        p_res = client.post("/api/pests/detect", files={"image": ("pest.jpg", f, "image/jpeg")}, headers=headers)
    assert p_res.status_code == 200, p_res.text
    assert p_res.json()["pest_name"]


def test_market_marketplace_logistics_assistant_and_admin():
    f_tok = _login("farmer1@agromind.in")
    b_tok = _login("buyer1@agromind.in")
    t_tok = _login("transport1@agromind.in")
    a_tok = _login("admin@agromind.in")

    # Market forecast
    fc = client.get("/api/market/forecast?crop=Rice&horizon_days=7")
    assert fc.status_code == 200
    assert len(fc.json()["ai_forecast"]["forecast_series"]) == 7

    # Buyer order + test-mode payment + QR traceability
    listings = client.get("/api/marketplace/listings").json()
    assert len(listings) >= 1
    ord_res = client.post(
        "/api/marketplace/orders",
        json={"listing_id": listings[0]["id"], "quantity_kg": 100.0},
        headers={"Authorization": f"Bearer {b_tok}"},
    )
    assert ord_res.status_code == 201, ord_res.text
    ord_id = ord_res.json()["id"]
    trc_code = ord_res.json()["traceability_code"]

    pay_res = client.post(f"/api/marketplace/orders/{ord_id}/pay-test", headers={"Authorization": f"Bearer {b_tok}"})
    assert pay_res.status_code == 200
    assert "Test Mode" in pay_res.json()["status"]

    trc = client.get(f"/api/traceability/{trc_code}")
    assert trc.status_code == 200
    assert trc.json()["qr_image_url"].startswith("/uploads/qrcodes/")

    # Logistics quote + booking + status progression
    quotes = client.get("/api/logistics/optimize?cargo_weight_kg=500&distance_km=40").json()["recommended_options"]
    assert len(quotes) >= 1
    tb = client.post(
        "/api/logistics/bookings",
        json={"order_id": ord_id, "vehicle_id": quotes[0]["vehicle_id"], "pickup_location": "Mandya", "dropoff_location": "Bengaluru", "distance_km": 40, "cargo_weight_kg": 500},
        headers={"Authorization": f"Bearer {f_tok}"},
    )
    assert tb.status_code == 201
    tb_id = tb.json()["id"]
    st_res = client.post(f"/api/logistics/bookings/{tb_id}/status?status_value=Delivered", headers={"Authorization": f"Bearer {t_tok}"})
    assert st_res.status_code == 200

    # Multilingual Assistant (Kannada)
    chat = client.post(
        "/api/assistant/chat",
        json={"message": "What crop suits low water?", "language": "kn"},
        headers={"Authorization": f"Bearer {f_tok}"},
    )
    assert chat.status_code == 200
    assert chat.json()["language"] == "kn"

    # Admin analytics & registries
    an = client.get("/api/admin/analytics", headers={"Authorization": f"Bearer {a_tok}"})
    assert an.status_code == 200
    assert an.json()["total_orders"] >= 1
    assert len(client.get("/api/admin/datasets").json()) >= 10
    assert len(client.get("/api/admin/models").json()) >= 7


def test_soil_status_notification_websocket_delivery():
    from app.database.session import SessionLocal
    from app.models.models import Notification, User
    from app.services.notification_service import create_notification

    token = _login("farmer1@agromind.in")
    with client.websocket_connect(f"/api/notifications/ws/{token}") as socket:
        db = SessionLocal()
        try:
            farmer = db.query(User).filter(User.email == "farmer1@agromind.in").first()
            create_notification(db, farmer.id, "Soil sample: In Transit", "Tracking update", "soil_report",
                                meta={"entity_type": "soil_booking", "booking_id": 12345, "status": "In Transit"})
        finally:
            db.close()
        event = socket.receive_json()
        assert event["meta"]["entity_type"] == "soil_booking"
        assert event["meta"]["status"] == "In Transit"
        db = SessionLocal()
        try:
            db.query(Notification).filter(Notification.id == event["id"]).delete(synchronize_session=False)
            db.commit()
        finally:
            db.close()
