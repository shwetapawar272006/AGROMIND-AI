"""
AgroMind AI — Demonstration Environment Seeder
Seeds realistic, clearly labelled Demonstration Data:
  - 1 Admin
  - 10 Farmers (across Karnataka, Maharashtra, Punjab, MP, AP)
  - 5 Buyers (supermarket, food processor, wholesaler, restaurant chain, exporter)
  - 3 Accredited Soil Testing Laboratories
  - 3 Transport Providers + Vehicles
  - 3 Agricultural Experts
  - Multiple Fields, Historical & Verified Soil Reports, Crop Recommendations,
    Crop Listings, Reverse Auctions, Group Sell Pools, Buyer Requests, Offers, Orders,
    Cold Storages, Government Schemes, Agri Inputs, Community Posts, Notifications,
    Dataset Registry, Model Registry, and real AGMARKNET historical mandi records.

All demo accounts share password: AgroDemo@2026
"""

from __future__ import annotations

import csv
import json
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.core.security import hash_password
from app.database.session import Base, SessionLocal, engine
from app.models.models import (
    AgriInputProduct,
    AuctionBid,
    BuyerProfile,
    BuyerRequest,
    ColdStorage,
    CommunityPost,
    CropListing,
    CropRecommendation,
    DatasetRegistry,
    ExpertProfile,
    FarmerProfile,
    FarmingExpense,
    Field,
    GovernmentScheme,
    GroupSellMember,
    GroupSellPool,
    LaboratoryProfile,
    MarketPrice,
    ModelRegistry,
    Negotiation,
    Notification,
    Order,
    PestReport,
    ReverseAuction,
    TraceabilityBatch,
    TransportProvider,
    TransportVehicle,
    User,
)

DEMO_PW = "AgroDemo@2026"


def main() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(User).filter(User.email == "farmer1@agromind.in").first():
            print("Demo records already seeded. Skipping duplicate user creation.")
            return

        pw_hash = hash_password(DEMO_PW)
        now = datetime.now(timezone.utc)

        # 1. Admin
        admin = User(
            email="admin@agromind.in",
            phone="+91-9000000001",
            full_name="AgroMind Platform Admin",
            password_hash=pw_hash,
            role="admin",
            state="Karnataka",
            district="Bengaluru Rural",
            latitude=13.0827,
            longitude=77.5877,
            is_verified=True,
            is_demo=True,
        )
        db.add(admin)

        # 2. 10 Farmers
        farmer_specs = [
            ("Ramesh Gowda", "Karnataka", "Mandya", 12.5218, 76.8951, 2.0, ["Groundnut", "Maize"], "Red Loam", "low", "kn"),
            ("Suresh Patil", "Maharashtra", "Nashik", 19.9975, 73.7898, 4.5, ["Onion", "Tomato"], "Black Cotton", "medium", "mr"),
            ("Gurpreet Singh", "Punjab", "Ludhiana", 30.9010, 75.8573, 6.0, ["Wheat", "Rice"], "Alluvial", "high", "hi"),
            ("Anitha Devi", "Karnataka", "Bengaluru Rural", 13.2846, 77.6078, 1.8, ["Tomato", "Mungbean"], "Red Loam", "medium", "kn"),
            ("Mahesh Yadav", "Madhya Pradesh", "Indore", 22.7196, 75.8577, 5.0, ["Soyabean", "Chickpea"], "Black Soil", "medium", "hi"),
            ("Venkatesh Reddy", "Andhra Pradesh", "Guntur", 16.3067, 80.4365, 3.2, ["Cotton", "Rice"], "Clay Loam", "medium", "en"),
            ("Kavitha Kulkarni", "Karnataka", "Mandya", 12.56, 76.91, 2.5, ["Groundnut", "Onion"], "Red Sandy", "low", "kn"),
            ("Prakash Deshmukh", "Maharashtra", "Nashik", 20.02, 73.81, 3.0, ["Onion", "Grapes"], "Medium Black", "medium", "mr"),
            ("Harbhajan Kaur", "Punjab", "Ludhiana", 30.88, 75.82, 4.0, ["Maize", "Wheat"], "Alluvial", "high", "hi"),
            ("Basavarajappa K", "Karnataka", "Bengaluru Rural", 13.25, 77.55, 2.2, ["Onion", "Maize"], "Red Loam", "low", "kn"),
        ]
        farmers = []
        for i, (name, st, dist, lat, lon, acres, crops, soil_t, water_lvl, lang) in enumerate(farmer_specs, start=1):
            u = User(
                email=f"farmer{i}@agromind.in",
                phone=f"+91-98100000{i:02d}",
                full_name=name,
                password_hash=pw_hash,
                role="farmer",
                preferred_language=lang,
                state=st,
                district=dist,
                latitude=lat,
                longitude=lon,
                is_verified=True,
                is_demo=True,
            )
            db.add(u)
            db.flush()
            db.add(FarmerProfile(
                user_id=u.id,
                total_land_acres=acres,
                primary_crops=crops,
                irrigation_sources=["Borewell", "Drip"] if water_lvl != "low" else ["Rainfed + Farm Pond"],
                soil_type=soil_t,
                kisan_id=f"KISAN-DEMO-{1000 + i}",
                bank_verified=True,
            ))
            farmers.append((u, acres, crops, soil_t, water_lvl))

        # 3. 5 Buyers
        buyer_specs = [
            ("FreshHarvest Supermarkets Ltd", "supermarket", "Bengaluru Rural", "Karnataka", 12.9716, 77.5946, ["Tomato", "Onion", "Groundnut", "Maize"]),
            ("Deccan Agro Food Processors", "processor", "Nashik", "Maharashtra", 19.98, 73.79, ["Onion", "Soyabean", "Tomato", "Maize"]),
            ("Kaveri APMC Wholesale Traders", "wholesaler", "Mandya", "Karnataka", 12.53, 76.90, ["Rice", "Groundnut", "Maize", "Onion"]),
            ("SpiceRoute Farm-to-Table Restaurants", "restaurant", "Bengaluru Rural", "Karnataka", 13.02, 77.61, ["Tomato", "Onion", "Chickpea"]),
            ("Bharat AgriExports Pvt Ltd", "exporter", "Indore", "Madhya Pradesh", 22.73, 75.88, ["Soyabean", "Cotton", "Chickpea", "Groundnut"]),
        ]
        buyers = []
        for i, (cname, cat, dist, st, lat, lon, pcrops) in enumerate(buyer_specs, start=1):
            u = User(
                email=f"buyer{i}@agromind.in",
                phone=f"+91-98200000{i:02d}",
                full_name=f"{cname} Procurement",
                password_hash=pw_hash,
                role="buyer",
                state=st,
                district=dist,
                latitude=lat,
                longitude=lon,
                is_verified=True,
                is_demo=True,
            )
            db.add(u)
            db.flush()
            db.add(BuyerProfile(
                user_id=u.id,
                company_name=cname,
                buyer_category=cat,
                gst_number=f"29AABCU960{i}R1ZM",
                preferred_crops=pcrops,
                min_quantity_kg=200.0,
                max_quantity_kg=25000.0,
                delivery_radius_km=350.0,
                rating=4.6 + (i * 0.06),
            ))
            buyers.append(u)

        # 4. 3 Soil Labs
        lab_specs = [
            ("Mandya KVK Soil & Water Testing Lab", "NABL-AG-101", "VC Farm Road, Mandya", "Mandya", "Karnataka", 12.532, 76.890, 300.0),
            ("UAS GKVK Accredited Soil Diagnostics", "NABL-AG-204", "GKVK Campus, Yelahanka, Bengaluru", "Bengaluru Rural", "Karnataka", 13.080, 77.579, 380.0),
            ("Sahyadri Precision Soil Lab", "NABL-AG-309", "Panchavati Agro Hub, Nashik", "Nashik", "Maharashtra", 20.005, 73.792, 350.0),
        ]
        labs = []
        for i, (lname, acc, addr, dist, st, lat, lon, charge) in enumerate(lab_specs, start=1):
            u = User(
                email=f"lab{i}@agromind.in",
                phone=f"+91-98300000{i:02d}",
                full_name=f"Dr. {lname.split()[0]} Lab Lead",
                password_hash=pw_hash,
                role="lab",
                state=st,
                district=dist,
                latitude=lat,
                longitude=lon,
                is_verified=True,
                is_demo=True,
            )
            db.add(u)
            db.flush()
            lp = LaboratoryProfile(
                user_id=u.id,
                lab_name=lname,
                accreditation_id=acc,
                address=addr,
                district=dist,
                state=st,
                latitude=lat,
                longitude=lon,
                services=["Macro NPK + pH", "Organic Carbon & EC", "Micronutrients (Zn, Fe, B)", "Digital PDF Soil Health Card"],
                charge_inr=charge,
                turnaround_hours=36,
                is_accredited=True,
            )
            db.add(lp)
            db.flush()
            labs.append((u, lp))

        # 5. 3 Transport Providers + Vehicles
        trans_specs = [
            ("Kaveri Krishi Logistics", "Mandya, Karnataka", 12.52, 76.90, [
                ("Mini Truck (Tata Ace)", "KA-11-AG-4021", 1500.0, 18.0, 450.0, False),
                ("Reefer Agri Van", "KA-11-RF-8812", 3000.0, 28.0, 900.0, True),
            ]),
            ("Sahyadri Farm Express", "Nashik, Maharashtra", 19.99, 73.79, [
                ("Pickup Truck (Bolero)", "MH-15-TR-2210", 2000.0, 20.0, 500.0, False),
                ("10-Ton Mandi Carrier", "MH-15-TR-7745", 10000.0, 34.0, 1400.0, False),
            ]),
            ("Nandi Cold-Chain & Freight", "Bengaluru Rural, Karnataka", 13.10, 77.59, [
                ("Insulated Reefer Truck", "KA-04-CC-9102", 5000.0, 32.0, 1200.0, True),
            ]),
        ]
        transporters = []
        for i, (cname, loc, lat, lon, vehs) in enumerate(trans_specs, start=1):
            u = User(
                email=f"transport{i}@agromind.in",
                phone=f"+91-98400000{i:02d}",
                full_name=f"{cname} Fleet Ops",
                password_hash=pw_hash,
                role="transport",
                state=loc.split(", ")[1],
                district=loc.split(", ")[0],
                latitude=lat,
                longitude=lon,
                is_verified=True,
                is_demo=True,
            )
            db.add(u)
            db.flush()
            tp = TransportProvider(
                user_id=u.id,
                company_name=cname,
                base_location=loc,
                latitude=lat,
                longitude=lon,
                service_radius_km=400.0,
                rating=4.7,
            )
            db.add(tp)
            db.flush()
            for vtype, reg, cap, rpk, base_c, cold in vehs:
                db.add(TransportVehicle(
                    provider_id=tp.id,
                    vehicle_type=vtype,
                    registration_number=reg,
                    capacity_kg=cap,
                    rate_per_km_inr=rpk,
                    base_charge_inr=base_c,
                    has_cold_chain=cold,
                    is_available=True,
                ))
            transporters.append(tp)

        # 6. 3 Agricultural Experts
        exp_specs = [
            ("Dr. Raghavendra Rao", "Soil Fertility & Dryland Agronomy", "Ph.D. Agronomy (UAS Bangalore)", 16, ["en", "kn", "hi"], "Mandya", "Karnataka"),
            ("Dr. Sunita Deshpande", "Horticulture, Onion & Plant Pathology", "Ph.D. Plant Pathology (MPKV Rahuri)", 12, ["en", "mr", "hi"], "Nashik", "Maharashtra"),
            ("Dr. Harpreet Gill", "Integrated Pest & Irrigation Engineering", "M.Sc. Agri Engineering (PAU Ludhiana)", 10, ["en", "hi"], "Ludhiana", "Punjab"),
        ]
        for i, (name, spec, qual, yrs, langs, dist, st) in enumerate(exp_specs, start=1):
            u = User(
                email=f"expert{i}@agromind.in",
                phone=f"+91-98500000{i:02d}",
                full_name=name,
                password_hash=pw_hash,
                role="expert",
                state=st,
                district=dist,
                latitude=13.0,
                longitude=77.5,
                is_verified=True,
                is_demo=True,
            )
            db.add(u)
            db.flush()
            db.add(ExpertProfile(
                user_id=u.id,
                specialization=spec,
                qualification=qual,
                experience_years=yrs,
                languages=langs,
                consultation_fee_inr=0.0,
                availability_slots=["Mon 10:00-12:00", "Wed 15:00-17:00", "Sat 09:30-11:30"],
                rating=4.9,
            ))

        # 7. Fields + Soil Reports + Soil Evolution history for Farmer 1..5
        fields = []
        for idx, (fuser, acres, crops, soil_t, water_lvl) in enumerate(farmers[:6]):
            poly = {
                "type": "Polygon",
                "coordinates": [[
                    [fuser.longitude - 0.002, fuser.latitude - 0.002],
                    [fuser.longitude + 0.002, fuser.latitude - 0.002],
                    [fuser.longitude + 0.002, fuser.latitude + 0.002],
                    [fuser.longitude - 0.002, fuser.latitude + 0.002],
                    [fuser.longitude - 0.002, fuser.latitude - 0.002],
                ]],
            }
            fld = Field(
                farmer_id=fuser.id,
                name=f"{fuser.district} Plot #{idx + 1}",
                area_acres=acres,
                soil_type=soil_t,
                irrigation_type="Drip" if water_lvl != "low" else "Rainfed / Protective Drip",
                water_availability=water_lvl,
                state=fuser.state,
                district=fuser.district,
                latitude=fuser.latitude,
                longitude=fuser.longitude,
                boundary_geojson=poly,
                current_crop=crops[0],
                planting_date=now - timedelta(days=48),
                latest_n=None, latest_p=None, latest_k=None, latest_ph=None, latest_oc=None,
                soil_data_source="Not Tested",
            )
            db.add(fld)
            db.flush()
            fields.append(fld)

        # Demo accounts do not receive synthetic soil measurements, OTPs, QR tokens, or lab reports.

        # 8. Marketplace Listings, Buyer Requests, Reverse Auction, Group Sell, Order
        listings = []
        listing_specs = [
            (farmers[0][0], fields[0], "Groundnut", "TMV-2", 1800.0, "Grade A", 68.0, 62.0, True),
            (farmers[1][0], fields[1], "Onion", "Nashik Red", 3200.0, "Grade A", 26.0, 22.0, True),
            (farmers[2][0], fields[2], "Wheat", "HD-2967", 4500.0, "Grade A", 24.5, 22.5, False),
            (farmers[3][0], fields[3], "Tomato", "Arka Rakshak", 1400.0, "Grade A", 28.0, 23.0, False),
            (farmers[4][0], fields[4], "Soyabean", "JS-335", 2600.0, "Grade B+", 51.0, 47.0, False),
        ]
        for fu, fl, crop, var, qty, grade, exp_p, min_p, auc_flag in listing_specs:
            l = CropListing(
                farmer_id=fu.id,
                field_id=fl.id,
                crop_name=crop,
                variety=var,
                quantity_kg=qty,
                available_quantity_kg=qty,
                quality_grade=grade,
                harvest_date=now + timedelta(days=5),
                expected_price_per_kg=exp_p,
                minimum_price_per_kg=min_p,
                location_district=fu.district,
                location_state=fu.state,
                latitude=fu.latitude,
                longitude=fu.longitude,
                description=f"Farm-fresh {var} {crop} directly from {fu.district} (Demo Listing).",
                is_auction_enabled=auc_flag,
            )
            db.add(l)
            db.flush()
            listings.append(l)
            if auc_flag:
                auc = ReverseAuction(
                    listing_id=l.id,
                    farmer_id=fu.id,
                    starting_min_price_per_kg=min_p,
                    ends_at=now + timedelta(hours=72),
                )
                db.add(auc)
                db.flush()
                db.add(AuctionBid(auction_id=auc.id, buyer_id=buyers[0].id, bid_price_per_kg=min_p + 3.0, quantity_kg=qty, notes="Direct pickup included"))
                db.add(AuctionBid(auction_id=auc.id, buyer_id=buyers[2].id, bid_price_per_kg=min_p + 4.5, quantity_kg=qty, notes="Immediate UPI/NEFT test-mode settlement"))

        db.add(BuyerRequest(buyer_id=buyers[0].id, crop_name="Groundnut", required_quantity_kg=1500.0, max_price_per_kg=72.0, preferred_grade="Grade A", delivery_location="Bengaluru Yeshwanthpur", latitude=13.02, longitude=77.55))
        db.add(BuyerRequest(buyer_id=buyers[1].id, crop_name="Onion", required_quantity_kg=5000.0, max_price_per_kg=28.0, preferred_grade="Grade A", delivery_location="Nashik Lasalgaon Hub", latitude=20.14, longitude=74.24))

        # Group Selling Pool (3 nearby farmers combining 300 kg onions each = 900 kg)
        pool = GroupSellPool(
            creator_id=farmers[0][0].id,
            crop_name="Onion",
            target_quantity_kg=900.0,
            total_committed_kg=900.0,
            target_price_per_kg=27.0,
            district="Mandya",
            state="Karnataka",
            harvest_window="Next 7 days",
            status="ReadyForBuyers",
        )
        db.add(pool)
        db.flush()
        for f_idx in [0, 6, 9]:
            db.add(GroupSellMember(pool_id=pool.id, farmer_id=farmers[f_idx][0].id, quantity_kg=300.0, consent_confirmed=True))

        # Sample Negotiation & Confirmed Order + Traceability
        db.add(Negotiation(
            listing_id=listings[0].id,
            farmer_id=farmers[0][0].id,
            buyer_id=buyers[0].id,
            offered_price_per_kg=66.5,
            quantity_kg=500.0,
            last_actor_role="buyer",
            message="Interested in 500 kg Grade-A Groundnut for Bengaluru supermarkets.",
            history=[{"actor": buyers[0].full_name, "role": "buyer", "price_per_kg": 66.5, "quantity_kg": 500.0, "message": "Initial offer", "at": now.isoformat()}],
            status="Pending",
        ))

        ord_demo = Order(
            order_code="ORD-DEMO01",
            listing_id=listings[2].id,
            farmer_id=farmers[2][0].id,
            buyer_id=buyers[2].id,
            crop_name="Wheat",
            quantity_kg=1000.0,
            agreed_price_per_kg=24.5,
            total_amount_inr=24500.0,
            status="Confirmed",
            payment_status="Test-Mode Paid",
            traceability_code="TRC-DEMO01",
        )
        db.add(ord_demo)
        db.add(TraceabilityBatch(
            batch_code="TRC-DEMO01",
            farmer_id=farmers[2][0].id,
            crop_name="Wheat",
            origin_district="Ludhiana, Punjab",
            harvest_date=now - timedelta(days=3),
            quality_grade="Grade A",
            handling_history=[
                {"event": "Harvested & Moisture Checked (11.8%)", "at": (now - timedelta(days=2)).isoformat()},
                {"event": "Order ORD-DEMO01 Confirmed", "at": now.isoformat()},
            ],
            organic_claimed=False,
        ))

        # 9. Cold Storages
        for name, dist, st, lat, lon, tot, avail, chg, crops in [
            ("Kaveri Agri Cold Hub", "Mandya", "Karnataka", 12.54, 76.92, 1200.0, 460.0, 42.0, ["Tomato", "Onion", "Potato", "Banana"]),
            ("Sahyadri Controlled Atmosphere Store", "Nashik", "Maharashtra", 20.05, 73.85, 2500.0, 920.0, 38.0, ["Onion", "Grapes", "Tomato", "Pomegranate"]),
            ("Bengaluru Agro Freeze & Packhouse", "Bengaluru Rural", "Karnataka", 13.15, 77.62, 1800.0, 610.0, 48.0, ["Tomato", "Capsicum", "Mango", "Strawberry"]),
        ]:
            db.add(ColdStorage(name=name, district=dist, state=st, latitude=lat, longitude=lon, total_capacity_tons=tot, available_capacity_tons=avail, charge_per_ton_day_inr=chg, supported_crops=crops))

        # 10. Verified Government Schemes
        schemes = [
            ("PM-KISAN", "Pradhan Mantri Kisan Samman Nidhi", "Ministry of Agriculture & Farmers Welfare", "Income Support", "Small & marginal landholding farmer families across India", "₹6,000 per year in three equal ₹2,000 DBT installments", ["Aadhaar Card", "Land Records (RoR/RTC)", "Bank Passbook"], "Apply via PM-KISAN portal or local CSC / Patwari.", "https://pmkisan.gov.in/"),
            ("PMFBY", "Pradhan Mantri Fasal Bima Yojana", "Ministry of Agriculture & Farmers Welfare", "Crop Insurance", "All farmers growing notified crops in notified areas (loanee & non-loanee)", "Uniform low farmer premium (2% Kharif, 1.5% Rabi, 5% commercial) covering natural calamities & yield losses", ["Land Possession Certificate", "Sowing Certificate", "Bank Account & Aadhaar"], "Enroll before seasonal cut-off via bank, CSC, or PMFBY portal.", "https://pmfby.gov.in/"),
            ("SHC", "Soil Health Card Scheme", "Department of Agriculture & Farmers Welfare", "Soil Testing", "All Indian farmers", "Free/subsidized soil sampling & crop-wise nutrient recommendation card every 2 years", ["Aadhaar", "Field Survey Number"], "Request sample collection at local Krishi Vigyan Kendra (KVK) or AgroMind Partner Lab.", "https://soilhealth.dac.gov.in/"),
            ("PMKSY", "Pradhan Mantri Krishi Sinchayee Yojana (Per Drop More Crop)", "Ministry of Agriculture", "Irrigation Subsidy", "Farmers adopting drip or sprinkler micro-irrigation", "45%-55% subsidy on drip/sprinkler system installation", ["Aadhaar", "RTC/7-12 Land Extract", "Quotation from empaneled supplier"], "Register through state horticulture/agriculture micro-irrigation portal.", "https://pmksy.gov.in/"),
            ("ENAM", "National Agriculture Market (eNAM)", "SFAC / Ministry of Agriculture", "Market Access", "Registered farmers selling at integrated APMC mandis", "Transparent pan-India electronic mandi bidding & direct online payment settlement", ["Aadhaar", "Bank Account", "Mandi Registration"], "Register online at eNAM portal or nearest APMC mandi desk.", "https://www.enam.gov.in/"),
        ]
        for code, name, min_, cat, elig, ben, docs, proc, url in schemes:
            db.add(GovernmentScheme(code=code, name=name, ministry=min_, category=cat, eligibility=elig, benefits=ben, required_documents=docs, application_process=proc, official_url=url))

        # 11. Agri Input Marketplace Products
        for sup, cat, pname, unit, price, dist, desc in [
            ("UAS Seed Kendra", "seed", "Groundnut TMV-2 Certified Seed", "25 kg bag", 2850.0, "Mandya", "High oil-content drought-tolerant groundnut variety."),
            ("Mahyco Agro Inputs", "seed", "Maize Hybrid NK-6240", "5 kg pack", 1420.0, "Bengaluru Rural", "105-day high-yielding Kharif/Rabi maize hybrid."),
            ("IFFCO Sahakari Store", "fertilizer", "IFFCO Nano Urea + DAP Combo", "1 bottle + 50 kg", 1590.0, "Mandya", "Government-notified cooperative price."),
            ("Jain Irrigation Dealer", "irrigation", "1-Acre Inline Drip Irrigation Kit", "1 acre set", 24500.0, "Nashik", "Eligible for PMKSY micro-irrigation subsidy."),
            ("Krishi Yantra Hub", "equipment", "Battery Knapsack Sprayer (16L)", "1 unit", 3200.0, "Indore", "Dual lithium battery with brass nozzles."),
        ]:
            db.add(AgriInputProduct(supplier_name=sup, category=cat, product_name=pname, unit=unit, price_inr=price, district=dist, description=desc))

        # 12. Community Posts & Sample Pest Report (clearly labelled Unverified)
        db.add(CommunityPost(author_id=farmers[0][0].id, title="Best intercrop with Groundnut in Mandya?", body="Has anyone tried 4:1 Groundnut + Pigeonpea intercropping under low rainfall?", category="Question", crop_tag="Groundnut", district="Mandya", replies=[{"author": "Dr. Raghavendra Rao", "role": "expert", "text": "Yes, 4:1 Groundnut + Pigeonpea stabilizes income and boosts total land equivalent ratio."}]))
        db.add(CommunityPost(author_id=farmers[1][0].id, title="Lasalgaon Onion arrivals rising this week", body="Observe morning arrival volume before dispatching Grade-A cured bulbs.", category="Market Info", crop_tag="Onion", district="Nashik"))
        db.add(PestReport(reporter_id=farmers[3][0].id, crop_name="Tomato", pest_name="Whitefly", severity="medium", latitude=13.28, longitude=77.60, district="Bengaluru Rural", description="Spotted whiteflies under tomato leaves during warm afternoon.", verification_status="Unverified", data_source_type="User-Submitted Data"))

        # 13. Seeded Farming Expenses & Notifications for Farmer 1
        db.add(FarmingExpense(farmer_id=f1_user.id, field_id=f1_field.id, crop_name="Groundnut", category="seeds", amount_inr=5400.0, notes="Seed purchase (Demo record)"))
        db.add(FarmingExpense(farmer_id=f1_user.id, field_id=f1_field.id, crop_name="Groundnut", category="fertilizer", amount_inr=3800.0, notes="Basal DAP & Gypsum (Demo record)"))
        db.add(Notification(user_id=f1_user.id, title="Verified Soil Report Available", message="Mandya KVK Lab uploaded your verified soil report (Score: 78.4/100).", category="soil_report"))
        db.add(Notification(user_id=f1_user.id, title="New Supermarket Offer Received", message="FreshHarvest Supermarkets offered ₹66.5/kg for 500 kg Groundnut.", category="buyer_offer"))

        # 14. Import real historical AGMARKNET subset (latest 800 rows across key crops) into market_prices table
        agm_clean = ROOT_DIR / "datasets" / "processed" / "market_prices" / "clean_daily.csv"
        if agm_clean.exists():
            # Take representative recent rows across crops
            per_crop_count = {}
            with agm_clean.open("r", encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            # Reverse so latest dates (2017) come first
            for r in reversed(rows):
                c = r["crop"]
                if per_crop_count.get(c, 0) >= 80:
                    continue
                per_crop_count[c] = per_crop_count.get(c, 0) + 1
                db.add(MarketPrice(
                    crop_name=c,
                    market_name=r["market"],
                    district=r["district"],
                    state=r["state"],
                    min_price_quintal=float(r["min_price"]),
                    max_price_quintal=float(r["max_price"]),
                    modal_price_quintal=float(r["modal_price"]),
                    arrival_tonnes=float(r["arrivals_tonnes"]),
                    price_date=datetime.strptime(r["date"], "%Y-%m-%d").replace(tzinfo=timezone.utc),
                    data_source_type="Historical Data",
                ))

        # 15. Sync DatasetRegistry and ModelRegistry tables from JSON metadata
        d_json = ROOT_DIR / "datasets" / "metadata" / "dataset_registry.json"
        if d_json.exists():
            for d in json.loads(d_json.read_text(encoding="utf-8")):
                db.add(DatasetRegistry(**d))

        m_json = ROOT_DIR / "trained_models" / "model_registry.json"
        if m_json.exists():
            for m in json.loads(m_json.read_text(encoding="utf-8")):
                db.add(ModelRegistry(**m))

        db.commit()
        print("AgroMind AI demo environment seeded successfully!")
    finally:
        db.close()


if __name__ == "__main__":
    main()
