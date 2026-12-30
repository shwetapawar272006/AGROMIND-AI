from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database.session import Base


def utcnow():
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    phone = Column(String(30), unique=True, index=True, nullable=True)
    full_name = Column(String(160), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(32), index=True, nullable=False, default="farmer")  # farmer, lab, collection_agent, buyer, transport, expert, admin
    preferred_language = Column(String(16), default="en", nullable=False)  # en, hi, kn, mr
    state = Column(String(100), nullable=True)
    district = Column(String(100), nullable=True)
    village = Column(String(100), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False)
    location_consent = Column(Boolean, default=True, nullable=False)
    memory_consent = Column(Boolean, default=True, nullable=False)

    farmer_profile = relationship("FarmerProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    buyer_profile = relationship("BuyerProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    lab_profile = relationship("LaboratoryProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    expert_profile = relationship("ExpertProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    transport_profile = relationship("TransportProvider", back_populates="user", uselist=False, cascade="all, delete-orphan")


class FarmerProfile(Base, TimestampMixin):
    __tablename__ = "farmer_profiles"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    total_land_acres = Column(Float, default=2.0, nullable=False)
    primary_crops = Column(JSON, default=list)
    irrigation_sources = Column(JSON, default=list)
    soil_type = Column(String(64), default="Red Loam")
    kisan_id = Column(String(64), nullable=True)
    bank_verified = Column(Boolean, default=False)

    user = relationship("User", back_populates="farmer_profile")


class BuyerProfile(Base, TimestampMixin):
    __tablename__ = "buyer_profiles"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    company_name = Column(String(200), nullable=False)
    buyer_category = Column(String(64), nullable=False)  # grocery_store, restaurant, supermarket, wholesaler, exporter, processor
    gst_number = Column(String(40), nullable=True)
    preferred_crops = Column(JSON, default=list)
    min_quantity_kg = Column(Float, default=100.0)
    max_quantity_kg = Column(Float, default=50000.0)
    delivery_radius_km = Column(Float, default=200.0)
    rating = Column(Float, default=4.5)

    user = relationship("User", back_populates="buyer_profile")


class LaboratoryProfile(Base, TimestampMixin):
    __tablename__ = "laboratory_profiles"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    lab_name = Column(String(200), nullable=False)
    accreditation_id = Column(String(80), nullable=True)
    address = Column(Text, nullable=False)
    district = Column(String(100), nullable=False)
    state = Column(String(100), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    services = Column(JSON, default=list)
    charge_inr = Column(Float, default=350.0, nullable=False)
    turnaround_hours = Column(Integer, default=48, nullable=False)
    is_accredited = Column(Boolean, default=True)

    user = relationship("User", back_populates="lab_profile")


class ExpertProfile(Base, TimestampMixin):
    __tablename__ = "expert_profiles"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    specialization = Column(String(160), nullable=False)
    qualification = Column(String(160), nullable=False)
    experience_years = Column(Integer, default=5)
    languages = Column(JSON, default=list)
    consultation_fee_inr = Column(Float, default=0.0)
    availability_slots = Column(JSON, default=list)
    rating = Column(Float, default=4.8)

    user = relationship("User", back_populates="expert_profile")


class TransportProvider(Base, TimestampMixin):
    __tablename__ = "transport_providers"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    company_name = Column(String(200), nullable=False)
    base_location = Column(String(160), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    service_radius_km = Column(Float, default=300.0)
    rating = Column(Float, default=4.6)

    user = relationship("User", back_populates="transport_profile")
    vehicles = relationship("TransportVehicle", back_populates="provider", cascade="all, delete-orphan")


class TransportVehicle(Base, TimestampMixin):
    __tablename__ = "transport_vehicles"

    id = Column(Integer, primary_key=True)
    provider_id = Column(Integer, ForeignKey("transport_providers.id", ondelete="CASCADE"), nullable=False)
    vehicle_type = Column(String(80), nullable=False)  # Mini Truck, Pickup Van, Reefer Truck, Tractor Trolley
    registration_number = Column(String(40), unique=True, nullable=False)
    capacity_kg = Column(Float, nullable=False)
    rate_per_km_inr = Column(Float, nullable=False)
    base_charge_inr = Column(Float, default=500.0)
    has_cold_chain = Column(Boolean, default=False)
    is_available = Column(Boolean, default=True)

    provider = relationship("TransportProvider", back_populates="vehicles")


class Field(Base, TimestampMixin):
    __tablename__ = "fields"

    id = Column(Integer, primary_key=True, index=True)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    name = Column(String(140), nullable=False)
    area_acres = Column(Float, nullable=False)
    soil_type = Column(String(64), default="Red Loam")
    irrigation_type = Column(String(64), default="Rainfed")
    water_availability = Column(String(32), default="medium")  # low, medium, high
    state = Column(String(100), nullable=False)
    district = Column(String(100), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    boundary_geojson = Column(JSON, nullable=True)
    current_crop = Column(String(80), nullable=True)
    planting_date = Column(DateTime(timezone=True), nullable=True)
    latest_n = Column(Float, nullable=True)
    latest_p = Column(Float, nullable=True)
    latest_k = Column(Float, nullable=True)
    latest_ph = Column(Float, nullable=True)
    latest_oc = Column(Float, nullable=True)
    soil_data_source = Column(String(64), default="Not Tested")


class SoilBooking(Base, TimestampMixin):
    __tablename__ = "soil_bookings"

    id = Column(Integer, primary_key=True, index=True)
    booking_code = Column(String(40), unique=True, index=True, nullable=False)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    field_id = Column(Integer, ForeignKey("fields.id", ondelete="CASCADE"), nullable=False)
    lab_id = Column(Integer, ForeignKey("laboratory_profiles.id", ondelete="CASCADE"), nullable=False)
    scheduled_date = Column(DateTime(timezone=True), nullable=False)
    status = Column(String(40), default="Booked", nullable=False)
    otp_code = Column(String(10), nullable=False)
    otp_expires_at = Column(DateTime(timezone=True), nullable=False)
    otp_verified = Column(Boolean, default=False)
    qr_payload = Column(String(255), nullable=False)
    qr_image_path = Column(String(255), nullable=True)
    charge_inr = Column(Float, nullable=False)
    notes = Column(Text, nullable=True)


class SoilSample(Base, TimestampMixin):
    __tablename__ = "soil_samples"

    id = Column(Integer, primary_key=True)
    booking_id = Column(Integer, ForeignKey("soil_bookings.id", ondelete="CASCADE"), unique=True, nullable=False)
    sample_tag = Column(String(60), unique=True, nullable=False)
    collected_at = Column(DateTime(timezone=True), nullable=True)
    collector_name = Column(String(120), nullable=True)
    depth_cm = Column(Float, default=15.0)
    agent_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    collected_latitude = Column(Float, nullable=True)
    collected_longitude = Column(Float, nullable=True)
    location_recorded_at = Column(DateTime(timezone=True), nullable=True)
    otp_verified_at = Column(DateTime(timezone=True), nullable=True)
    otp_attempts = Column(Integer, default=0, nullable=False)
    status_history = Column(JSON, default=list)


class SoilReport(Base, TimestampMixin):
    __tablename__ = "soil_reports"

    id = Column(Integer, primary_key=True, index=True)
    booking_id = Column(Integer, ForeignKey("soil_bookings.id", ondelete="SET NULL"), nullable=True)
    field_id = Column(Integer, ForeignKey("fields.id", ondelete="CASCADE"), index=True, nullable=False)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    lab_id = Column(Integer, ForeignKey("laboratory_profiles.id", ondelete="SET NULL"), nullable=True)
    nitrogen = Column(Float, nullable=False)
    phosphorus = Column(Float, nullable=False)
    potassium = Column(Float, nullable=False)
    ph = Column(Float, nullable=False)
    organic_carbon = Column(Float, default=0.55)
    electrical_conductivity = Column(Float, default=0.35)
    moisture_pct = Column(Float, default=22.0)
    zinc_ppm = Column(Float, default=0.8)
    iron_ppm = Column(Float, default=4.5)
    health_score = Column(Float, nullable=False)
    recommendations_text = Column(Text, nullable=True)
    soil_analysis = Column(JSON, nullable=True)
    fertilizer_recommendations = Column(JSON, nullable=True)
    crop_recommendations = Column(JSON, nullable=True)
    lab_attachment_path = Column(String(500), nullable=True)
    pdf_path = Column(String(255), nullable=True)
    data_source_type = Column(String(64), default="Laboratory-Verified Data", nullable=False)
    tested_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class CropRecommendation(Base, TimestampMixin):
    __tablename__ = "crop_recommendations"

    id = Column(Integer, primary_key=True)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    field_id = Column(Integer, ForeignKey("fields.id", ondelete="SET NULL"), nullable=True)
    input_features = Column(JSON, nullable=False)
    top_recommendations = Column(JSON, nullable=False)
    model_name = Column(String(100), nullable=False)
    model_version = Column(String(40), nullable=False)
    data_source_type = Column(String(64), default="Model Prediction", nullable=False)


class CropDiseaseDetection(Base, TimestampMixin):
    __tablename__ = "crop_diseases"

    id = Column(Integer, primary_key=True)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    field_id = Column(Integer, ForeignKey("fields.id", ondelete="SET NULL"), nullable=True)
    image_path = Column(String(255), nullable=False)
    heatmap_path = Column(String(255), nullable=True)
    crop_name = Column(String(80), nullable=False)
    disease_name = Column(String(160), nullable=False)
    confidence = Column(Float, nullable=False)
    affected_area_pct = Column(Float, nullable=True)
    severity_note = Column(Text, nullable=True)
    symptoms = Column(JSON, default=list)
    preventive_measures = Column(JSON, default=list)
    model_version = Column(String(40), nullable=False)
    data_source_type = Column(String(64), default="Model Prediction", nullable=False)


class PestReport(Base, TimestampMixin):
    __tablename__ = "pest_reports"

    id = Column(Integer, primary_key=True)
    reporter_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    field_id = Column(Integer, ForeignKey("fields.id", ondelete="SET NULL"), nullable=True)
    crop_name = Column(String(80), nullable=False)
    pest_name = Column(String(120), nullable=False)
    confidence = Column(Float, nullable=True)
    severity = Column(String(32), default="medium")
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    district = Column(String(100), nullable=False)
    image_path = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    verification_status = Column(String(32), default="Unverified", nullable=False)  # Unverified, Expert Verified, Dismissed
    verified_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    data_source_type = Column(String(64), default="User-Submitted Data", nullable=False)


class SatelliteObservation(Base, TimestampMixin):
    __tablename__ = "satellite_observations"

    id = Column(Integer, primary_key=True)
    field_id = Column(Integer, ForeignKey("fields.id", ondelete="CASCADE"), index=True, nullable=False)
    scene_id = Column(String(120), nullable=False)
    satellite_name = Column(String(64), default="Sentinel-2 L2A", nullable=False)
    observation_date = Column(DateTime(timezone=True), nullable=False)
    cloud_cover_pct = Column(Float, nullable=False)
    ndvi_mean = Column(Float, nullable=True)
    ndvi_min = Column(Float, nullable=True)
    ndvi_max = Column(Float, nullable=True)
    vegetation_status = Column(String(64), nullable=False)
    anomaly_detected = Column(Boolean, default=False)
    thumbnail_url = Column(String(500), nullable=True)
    raw_metadata = Column(JSON, default=dict)
    data_source_type = Column(String(64), default="Live API Data", nullable=False)


class CropListing(Base, TimestampMixin):
    __tablename__ = "crop_listings"

    id = Column(Integer, primary_key=True, index=True)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    field_id = Column(Integer, ForeignKey("fields.id", ondelete="SET NULL"), nullable=True)
    crop_name = Column(String(100), index=True, nullable=False)
    variety = Column(String(100), nullable=True)
    quantity_kg = Column(Float, nullable=False)
    available_quantity_kg = Column(Float, nullable=False)
    quality_grade = Column(String(32), default="Grade A", nullable=False)
    harvest_date = Column(DateTime(timezone=True), nullable=False)
    expected_price_per_kg = Column(Float, nullable=False)
    minimum_price_per_kg = Column(Float, nullable=False)
    location_district = Column(String(100), nullable=False)
    location_state = Column(String(100), nullable=False)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    images = Column(JSON, default=list)
    description = Column(Text, nullable=True)
    is_auction_enabled = Column(Boolean, default=False)
    status = Column(String(32), default="Active", nullable=False)  # Active, In Negotiation, Sold, Closed


class BuyerRequest(Base, TimestampMixin):
    __tablename__ = "buyer_requests"

    id = Column(Integer, primary_key=True)
    buyer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    listing_id = Column(Integer, ForeignKey("crop_listings.id", ondelete="SET NULL"), nullable=True)
    crop_name = Column(String(100), index=True, nullable=False)
    required_quantity_kg = Column(Float, nullable=False)
    max_price_per_kg = Column(Float, nullable=False)
    preferred_grade = Column(String(32), default="Grade A")
    delivery_location = Column(String(160), nullable=False)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    needed_by_date = Column(DateTime(timezone=True), nullable=True)
    status = Column(String(32), default="Open", nullable=False)


class Negotiation(Base, TimestampMixin):
    __tablename__ = "negotiations"

    id = Column(Integer, primary_key=True)
    listing_id = Column(Integer, ForeignKey("crop_listings.id", ondelete="CASCADE"), nullable=False)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    buyer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    offered_price_per_kg = Column(Float, nullable=False)
    quantity_kg = Column(Float, nullable=False)
    last_actor_role = Column(String(32), nullable=False)
    message = Column(Text, nullable=True)
    history = Column(JSON, default=list)
    status = Column(String(32), default="Pending", nullable=False)  # Pending, Countered, Accepted, Rejected


class ReverseAuction(Base, TimestampMixin):
    __tablename__ = "reverse_auctions"

    id = Column(Integer, primary_key=True)
    listing_id = Column(Integer, ForeignKey("crop_listings.id", ondelete="CASCADE"), nullable=False)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    starting_min_price_per_kg = Column(Float, nullable=False)
    ends_at = Column(DateTime(timezone=True), nullable=False)
    winning_bid_id = Column(Integer, nullable=True)
    status = Column(String(32), default="Open", nullable=False)  # Open, Awarded, Closed


class AuctionBid(Base, TimestampMixin):
    __tablename__ = "auction_bids"

    id = Column(Integer, primary_key=True)
    auction_id = Column(Integer, ForeignKey("reverse_auctions.id", ondelete="CASCADE"), index=True, nullable=False)
    buyer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    bid_price_per_kg = Column(Float, nullable=False)
    quantity_kg = Column(Float, nullable=False)
    notes = Column(Text, nullable=True)


class GroupSellPool(Base, TimestampMixin):
    __tablename__ = "group_sell_pools"

    id = Column(Integer, primary_key=True)
    creator_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    crop_name = Column(String(100), nullable=False)
    target_quantity_kg = Column(Float, nullable=False)
    total_committed_kg = Column(Float, default=0.0, nullable=False)
    target_price_per_kg = Column(Float, nullable=False)
    district = Column(String(100), nullable=False)
    state = Column(String(100), nullable=False)
    harvest_window = Column(String(80), nullable=False)
    status = Column(String(32), default="Open", nullable=False)  # Open, ReadyForBuyers, Sold


class GroupSellMember(Base, TimestampMixin):
    __tablename__ = "group_sell_members"

    id = Column(Integer, primary_key=True)
    pool_id = Column(Integer, ForeignKey("group_sell_pools.id", ondelete="CASCADE"), nullable=False)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    quantity_kg = Column(Float, nullable=False)
    consent_confirmed = Column(Boolean, default=True, nullable=False)


class Order(Base, TimestampMixin):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    order_code = Column(String(40), unique=True, index=True, nullable=False)
    listing_id = Column(Integer, ForeignKey("crop_listings.id", ondelete="SET NULL"), nullable=True)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    buyer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    crop_name = Column(String(100), nullable=False)
    quantity_kg = Column(Float, nullable=False)
    agreed_price_per_kg = Column(Float, nullable=False)
    total_amount_inr = Column(Float, nullable=False)
    status = Column(String(32), default="Confirmed", nullable=False)  # Confirmed, In Transit, Delivered, Completed, Cancelled
    payment_status = Column(String(32), default="Pending", nullable=False)  # Pending, Test-Mode Paid, Escrow Released
    traceability_code = Column(String(60), nullable=True)


class Payment(Base, TimestampMixin):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    payer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    payee_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    amount_inr = Column(Float, nullable=False)
    payment_mode = Column(String(32), default="test_mode", nullable=False)
    transaction_ref = Column(String(80), unique=True, nullable=False)
    status = Column(String(32), default="Simulated Success (Test Mode)", nullable=False)


class TransportBooking(Base, TimestampMixin):
    __tablename__ = "transport_bookings"

    id = Column(Integer, primary_key=True)
    booking_code = Column(String(40), unique=True, nullable=False)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="SET NULL"), nullable=True)
    requester_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    provider_id = Column(Integer, ForeignKey("transport_providers.id", ondelete="CASCADE"), nullable=False)
    vehicle_id = Column(Integer, ForeignKey("transport_vehicles.id", ondelete="CASCADE"), nullable=False)
    pickup_location = Column(String(200), nullable=False)
    dropoff_location = Column(String(200), nullable=False)
    distance_km = Column(Float, nullable=False)
    cargo_weight_kg = Column(Float, nullable=False)
    estimated_cost_inr = Column(Float, nullable=False)
    pickup_date = Column(DateTime(timezone=True), nullable=False)
    status = Column(String(32), default="Requested", nullable=False)  # Requested, Accepted, Picked Up, In Transit, Delivered


class ColdStorage(Base, TimestampMixin):
    __tablename__ = "cold_storages"

    id = Column(Integer, primary_key=True)
    name = Column(String(180), nullable=False)
    district = Column(String(100), nullable=False)
    state = Column(String(100), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    total_capacity_tons = Column(Float, nullable=False)
    available_capacity_tons = Column(Float, nullable=False)
    charge_per_ton_day_inr = Column(Float, nullable=False)
    supported_crops = Column(JSON, default=list)
    temperature_range_c = Column(String(40), default="2°C to 8°C")


class ColdStorageBooking(Base, TimestampMixin):
    __tablename__ = "cold_storage_bookings"

    id = Column(Integer, primary_key=True)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    storage_id = Column(Integer, ForeignKey("cold_storages.id", ondelete="CASCADE"), nullable=False)
    crop_name = Column(String(80), nullable=False)
    quantity_tons = Column(Float, nullable=False)
    days = Column(Integer, nullable=False)
    total_charge_inr = Column(Float, nullable=False)
    status = Column(String(32), default="Requested", nullable=False)


class WeatherObservation(Base, TimestampMixin):
    __tablename__ = "weather_observations"

    id = Column(Integer, primary_key=True)
    district = Column(String(100), index=True, nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    temperature_c = Column(Float, nullable=False)
    humidity_pct = Column(Float, nullable=False)
    rainfall_mm = Column(Float, nullable=False)
    wind_speed_kmh = Column(Float, nullable=False)
    forecast_summary = Column(JSON, default=dict)
    advisories = Column(JSON, default=list)
    data_source_type = Column(String(64), default="Live API Data", nullable=False)
    observed_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class MarketPrice(Base, TimestampMixin):
    __tablename__ = "market_prices"

    id = Column(Integer, primary_key=True)
    crop_name = Column(String(100), index=True, nullable=False)
    market_name = Column(String(140), index=True, nullable=False)
    district = Column(String(100), nullable=False)
    state = Column(String(100), nullable=False)
    min_price_quintal = Column(Float, nullable=False)
    max_price_quintal = Column(Float, nullable=False)
    modal_price_quintal = Column(Float, nullable=False)
    arrival_tonnes = Column(Float, default=0.0)
    price_date = Column(DateTime(timezone=True), index=True, nullable=False)
    data_source_type = Column(String(64), default="Historical Data", nullable=False)


class PricePrediction(Base, TimestampMixin):
    __tablename__ = "price_predictions"

    id = Column(Integer, primary_key=True)
    crop_name = Column(String(100), index=True, nullable=False)
    market_name = Column(String(140), nullable=False)
    horizon_days = Column(Integer, nullable=False)
    predicted_modal_price_quintal = Column(Float, nullable=False)
    demand_indicator = Column(String(32), nullable=False)
    confidence_interval = Column(JSON, default=dict)
    model_version = Column(String(40), nullable=False)
    data_source_type = Column(String(64), default="Model Prediction", nullable=False)


class CropYieldPrediction(Base, TimestampMixin):
    __tablename__ = "crop_yield_predictions"

    id = Column(Integer, primary_key=True)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    field_id = Column(Integer, ForeignKey("fields.id", ondelete="SET NULL"), nullable=True)
    crop_name = Column(String(100), nullable=False)
    area_acres = Column(Float, nullable=False)
    predicted_yield_quintal_per_acre = Column(Float, nullable=False)
    total_predicted_quintals = Column(Float, nullable=False)
    uncertainty_pct = Column(Float, nullable=False)
    model_name = Column(String(100), nullable=False)
    data_source_type = Column(String(64), default="Model Prediction", nullable=False)


class FarmingExpense(Base, TimestampMixin):
    __tablename__ = "farming_expenses"

    id = Column(Integer, primary_key=True)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    field_id = Column(Integer, ForeignKey("fields.id", ondelete="SET NULL"), nullable=True)
    crop_name = Column(String(100), nullable=False)
    category = Column(String(64), nullable=False)  # seeds, fertilizer, labour, machinery, irrigation, pesticide, transport, other
    amount_inr = Column(Float, nullable=False)
    expense_date = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    notes = Column(Text, nullable=True)


class HarvestRecord(Base, TimestampMixin):
    __tablename__ = "harvest_records"

    id = Column(Integer, primary_key=True)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    field_id = Column(Integer, ForeignKey("fields.id", ondelete="SET NULL"), nullable=True)
    crop_name = Column(String(100), nullable=False)
    harvest_date = Column(DateTime(timezone=True), nullable=False)
    quantity_kg = Column(Float, nullable=False)
    revenue_inr = Column(Float, default=0.0)
    total_cost_inr = Column(Float, default=0.0)
    net_profit_inr = Column(Float, default=0.0)


class CropPlan(Base, TimestampMixin):
    __tablename__ = "crop_plans"

    id = Column(Integer, primary_key=True)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    field_id = Column(Integer, ForeignKey("fields.id", ondelete="SET NULL"), nullable=True)
    query_prompt = Column(Text, nullable=True)
    recommended_crop = Column(String(100), nullable=False)
    season = Column(String(40), nullable=False)
    plan_payload = Column(JSON, nullable=False)
    status = Column(String(32), default="Active", nullable=False)


class IrrigationRecord(Base, TimestampMixin):
    __tablename__ = "irrigation_records"

    id = Column(Integer, primary_key=True)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    field_id = Column(Integer, ForeignKey("fields.id", ondelete="CASCADE"), nullable=False)
    crop_name = Column(String(80), nullable=False)
    irrigation_method = Column(String(64), nullable=False)
    water_liters = Column(Float, nullable=False)
    schedule_payload = Column(JSON, default=dict)
    sensor_device_id = Column(String(80), nullable=True)
    sensor_reading = Column(JSON, nullable=True)


class FarmingActivity(Base, TimestampMixin):
    __tablename__ = "farming_activities"

    id = Column(Integer, primary_key=True)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    plan_id = Column(Integer, ForeignKey("crop_plans.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(160), nullable=False)
    activity_type = Column(String(64), nullable=False)
    due_date = Column(DateTime(timezone=True), nullable=False)
    completed = Column(Boolean, default=False)
    notes = Column(Text, nullable=True)


class Notification(Base, TimestampMixin):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title = Column(String(180), nullable=False)
    message = Column(Text, nullable=False)
    category = Column(String(64), nullable=False)  # soil_report, weather, buyer_offer, order, transport, price_alert, advisory, emergency
    channel = Column(String(32), default="in_app", nullable=False)
    is_read = Column(Boolean, default=False, nullable=False)
    meta = Column(JSON, default=dict)


class GovernmentScheme(Base, TimestampMixin):
    __tablename__ = "government_schemes"

    id = Column(Integer, primary_key=True)
    code = Column(String(64), unique=True, nullable=False)
    name = Column(String(200), nullable=False)
    ministry = Column(String(200), nullable=False)
    category = Column(String(80), nullable=False)
    eligibility = Column(Text, nullable=False)
    benefits = Column(Text, nullable=False)
    required_documents = Column(JSON, default=list)
    application_process = Column(Text, nullable=False)
    official_url = Column(String(300), nullable=False)
    states_applicable = Column(String(120), default="All India")


class ChatSession(Base, TimestampMixin):
    __tablename__ = "chat_sessions"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(160), default="AgroMind Assistant Chat")
    language = Column(String(16), default="en")


class ChatMessage(Base, TimestampMixin):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True, nullable=False)
    sender = Column(String(20), nullable=False)  # user, assistant
    content = Column(Text, nullable=False)
    language = Column(String(16), default="en")
    citations = Column(JSON, default=list)


class FarmingMemory(Base, TimestampMixin):
    __tablename__ = "farming_memories"

    id = Column(Integer, primary_key=True)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    memory_key = Column(String(100), nullable=False)
    memory_value = Column(Text, nullable=False)
    source_module = Column(String(64), nullable=False)


class AgriculturalConsultation(Base, TimestampMixin):
    __tablename__ = "agricultural_consultations"

    id = Column(Integer, primary_key=True)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    expert_id = Column(Integer, ForeignKey("expert_profiles.id", ondelete="CASCADE"), nullable=False)
    topic = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    scheduled_slot = Column(String(80), nullable=False)
    status = Column(String(32), default="Requested", nullable=False)
    expert_response = Column(Text, nullable=True)


class CommunityPost(Base, TimestampMixin):
    __tablename__ = "community_posts"

    id = Column(Integer, primary_key=True)
    author_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(200), nullable=False)
    body = Column(Text, nullable=False)
    category = Column(String(64), default="Question")
    crop_tag = Column(String(80), nullable=True)
    district = Column(String(100), nullable=True)
    image_path = Column(String(255), nullable=True)
    is_reported = Column(Boolean, default=False)
    moderation_status = Column(String(32), default="Published")
    replies = Column(JSON, default=list)


class AgriInputProduct(Base, TimestampMixin):
    __tablename__ = "agri_inputs"

    id = Column(Integer, primary_key=True)
    supplier_name = Column(String(160), nullable=False)
    category = Column(String(64), nullable=False)  # seed, fertilizer, equipment, irrigation, tool
    product_name = Column(String(180), nullable=False)
    unit = Column(String(40), nullable=False)
    price_inr = Column(Float, nullable=False)
    district = Column(String(100), nullable=False)
    in_stock = Column(Boolean, default=True)
    description = Column(Text, nullable=True)


class TraceabilityBatch(Base, TimestampMixin):
    __tablename__ = "traceability_batches"

    id = Column(Integer, primary_key=True)
    batch_code = Column(String(64), unique=True, index=True, nullable=False)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="SET NULL"), nullable=True)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    crop_name = Column(String(100), nullable=False)
    origin_district = Column(String(120), nullable=False)
    harvest_date = Column(DateTime(timezone=True), nullable=False)
    quality_grade = Column(String(32), nullable=False)
    soil_report_id = Column(Integer, nullable=True)
    handling_history = Column(JSON, default=list)
    qr_image_path = Column(String(255), nullable=True)
    organic_claimed = Column(Boolean, default=False)


class Review(Base, TimestampMixin):
    __tablename__ = "reviews"

    id = Column(Integer, primary_key=True)
    reviewer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    target_user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    rating = Column(Integer, nullable=False)
    comment = Column(Text, nullable=True)


class AuditLog(Base, TimestampMixin):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action = Column(String(120), nullable=False)
    resource = Column(String(120), nullable=False)
    details = Column(JSON, default=dict)
    ip_address = Column(String(64), nullable=True)


class DatasetRegistry(Base, TimestampMixin):
    __tablename__ = "dataset_registry"

    id = Column(Integer, primary_key=True)
    dataset_name = Column(String(160), unique=True, nullable=False)
    original_source = Column(String(300), nullable=False)
    download_date = Column(String(40), nullable=False)
    file_name = Column(String(200), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    sha256 = Column(String(80), nullable=False)
    num_records = Column(Integer, nullable=False)
    features = Column(JSON, default=list)
    target_variable = Column(String(100), nullable=True)
    license_name = Column(String(120), nullable=False)
    citation = Column(Text, nullable=False)
    preprocessing_status = Column(String(64), nullable=False)
    model_using = Column(String(160), nullable=True)
    version = Column(String(40), default="1.0.0")


class ModelRegistry(Base, TimestampMixin):
    __tablename__ = "model_registry"

    id = Column(Integer, primary_key=True)
    model_name = Column(String(160), unique=True, nullable=False)
    model_version = Column(String(40), nullable=False)
    dataset_version = Column(String(40), nullable=False)
    training_date = Column(String(40), nullable=False)
    evaluation_metrics = Column(JSON, default=dict)
    features = Column(JSON, default=list)
    known_limitations = Column(Text, nullable=False)
    artifact_path = Column(String(255), nullable=False)
    training_dataset = Column(Text, nullable=True)
    training_dataset_license_note = Column(Text, nullable=True)


Index("ix_market_crop_date", MarketPrice.crop_name, MarketPrice.price_date)
Index("ix_notif_user_read", Notification.user_id, Notification.is_read)
