import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel, Field as PydField
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decode_token, get_current_user, require_roles
from app.database.session import get_db
from app.models.models import (
    AuctionBid,
    BuyerProfile,
    BuyerRequest,
    CropListing,
    GroupSellMember,
    GroupSellPool,
    HarvestRecord,
    Negotiation,
    Order,
    Payment,
    ReverseAuction,
    TraceabilityBatch,
    User,
)
from app.services.geo_weather_service import haversine_km
from app.services.notification_service import create_notification, ws_manager

router = APIRouter(prefix="/api/marketplace", tags=["B2B Marketplace, Matching, Auctions & Group Sell"])


class ListingCreate(BaseModel):
    field_id: Optional[int] = None
    crop_name: str
    variety: Optional[str] = None
    quantity_kg: float = PydField(..., gt=0)
    quality_grade: str = "Grade A"
    harvest_date: Optional[str] = None
    expected_price_per_kg: float = PydField(..., gt=0)
    minimum_price_per_kg: float = PydField(..., gt=0)
    location_district: str
    location_state: str
    description: Optional[str] = None
    enable_reverse_auction: bool = False
    auction_hours: int = 48


class BuyerRequestCreate(BaseModel):
    listing_id: Optional[int] = None
    crop_name: str
    required_quantity_kg: float = PydField(..., gt=0)
    max_price_per_kg: float = PydField(..., gt=0)
    preferred_grade: str = "Grade A"
    delivery_location: str


class NegotiationOffer(BaseModel):
    listing_id: int
    offered_price_per_kg: float = PydField(..., gt=0)
    quantity_kg: float = PydField(..., gt=0)
    message: Optional[str] = None


class AuctionBidCreate(BaseModel):
    bid_price_per_kg: float = PydField(..., gt=0)
    quantity_kg: float = PydField(..., gt=0)
    notes: Optional[str] = None


class GroupPoolCreate(BaseModel):
    crop_name: str
    target_quantity_kg: float = PydField(..., gt=0)
    initial_contribution_kg: float = PydField(..., gt=0)
    target_price_per_kg: float = PydField(..., gt=0)
    district: str
    state: str
    harvest_window: str = "Next 14 days"


class GroupJoinRequest(BaseModel):
    quantity_kg: float = PydField(..., gt=0)
    consent_confirmed: bool = True


class OrderCreate(BaseModel):
    listing_id: int
    quantity_kg: float = PydField(..., gt=0)
    agreed_price_per_kg: Optional[float] = None


@router.get("/listings")
def list_listings(
    crop: Optional[str] = None,
    district: Optional[str] = None,
    max_price: Optional[float] = None,
    min_qty: Optional[float] = None,
    db: Session = Depends(get_db),
):
    q = db.query(CropListing)
    if crop:
        q = q.filter(CropListing.crop_name.ilike(f"%{crop}%"))
    if district:
        q = q.filter(CropListing.location_district.ilike(f"%{district}%"))
    if max_price is not None:
        q = q.filter(CropListing.expected_price_per_kg <= max_price)
    if min_qty is not None:
        q = q.filter(CropListing.available_quantity_kg >= min_qty)

    rows = q.order_by(CropListing.id.desc()).all()
    out = []
    for l in rows:
        farmer = db.query(User).filter(User.id == l.farmer_id).first()
        auction = db.query(ReverseAuction).filter(ReverseAuction.listing_id == l.id).first()
        out.append({
            "id": l.id,
            "farmer_id": l.farmer_id,
            "farmer_name": farmer.full_name if farmer else "Farmer",
            "crop_name": l.crop_name,
            "variety": l.variety,
            "quantity_kg": l.quantity_kg,
            "available_quantity_kg": l.available_quantity_kg,
            "quality_grade": l.quality_grade,
            "harvest_date": l.harvest_date.date().isoformat(),
            "expected_price_per_kg": l.expected_price_per_kg,
            "minimum_price_per_kg": l.minimum_price_per_kg,
            "location_district": l.location_district,
            "location_state": l.location_state,
            "description": l.description,
            "is_auction_enabled": l.is_auction_enabled,
            "auction_id": auction.id if auction else None,
            "status": l.status,
        })
    return out


@router.post("/listings", status_code=status.HTTP_201_CREATED)
def create_listing(
    payload: ListingCreate,
    current_user: User = Depends(require_roles("farmer", "admin")),
    db: Session = Depends(get_db),
):
    h_date = datetime.fromisoformat(payload.harvest_date) if payload.harvest_date else datetime.now(timezone.utc)
    listing = CropListing(
        farmer_id=current_user.id,
        field_id=payload.field_id,
        crop_name=payload.crop_name,
        variety=payload.variety,
        quantity_kg=payload.quantity_kg,
        available_quantity_kg=payload.quantity_kg,
        quality_grade=payload.quality_grade,
        harvest_date=h_date,
        expected_price_per_kg=payload.expected_price_per_kg,
        minimum_price_per_kg=payload.minimum_price_per_kg,
        location_district=payload.location_district,
        location_state=payload.location_state,
        latitude=current_user.latitude or 13.08,
        longitude=current_user.longitude or 77.58,
        description=payload.description,
        is_auction_enabled=payload.enable_reverse_auction,
    )
    db.add(listing)
    db.flush()

    auction_id = None
    if payload.enable_reverse_auction:
        auc = ReverseAuction(
            listing_id=listing.id,
            farmer_id=current_user.id,
            starting_min_price_per_kg=payload.minimum_price_per_kg,
            ends_at=datetime.now(timezone.utc) + timedelta(hours=payload.auction_hours),
        )
        db.add(auc)
        db.flush()
        auction_id = auc.id

    db.commit()
    db.refresh(listing)
    return {"id": listing.id, "auction_id": auction_id, "status": listing.status}


@router.get("/match/{listing_id}")
def intelligent_buyer_matching(listing_id: int, db: Session = Depends(get_db)):
    listing = db.query(CropListing).filter(CropListing.id == listing_id).first()
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")

    buyers = db.query(BuyerProfile).all()
    open_reqs = db.query(BuyerRequest).filter(BuyerRequest.status == "Open").all()
    matches = []

    for bp in buyers:
        b_user = db.query(User).filter(User.id == bp.user_id).first()
        if not b_user:
            continue
        pref_crops = [c.lower() for c in (bp.preferred_crops or [])]
        crop_match = 1.0 if listing.crop_name.lower() in pref_crops else 0.35
        qty_fit = 1.0 if (bp.min_quantity_kg <= listing.available_quantity_kg <= bp.max_quantity_kg) else 0.55

        dist_km = haversine_km(
            listing.latitude or 13.08,
            listing.longitude or 77.58,
            b_user.latitude or 13.08,
            b_user.longitude or 77.58,
        )
        loc_score = max(0.2, 1.0 - (dist_km / max(bp.delivery_radius_km, 100.0)) * 0.5)

        req_match = next((r for r in open_reqs if r.buyer_id == bp.user_id and r.crop_name.lower() == listing.crop_name.lower()), None)
        price_fit = 1.0 if (not req_match or req_match.max_price_per_kg >= listing.minimum_price_per_kg) else 0.45

        score = round((0.40 * crop_match + 0.25 * qty_fit + 0.20 * loc_score + 0.15 * price_fit) * 100.0, 1)
        reasons = [
            f"{bp.buyer_category.replace('_', ' ').title()} actively procures {listing.crop_name}" if crop_match == 1.0 else "Open to regional agricultural produce",
            f"Distance: {dist_km} km ({b_user.district}, {b_user.state})",
            f"Volume fit: accepts {int(bp.min_quantity_kg)}–{int(bp.max_quantity_kg)} kg",
        ]
        if req_match:
            reasons.append(f"Active purchase request up to ₹{req_match.max_price_per_kg}/kg")

        matches.append({
            "buyer_user_id": bp.user_id,
            "company_name": bp.company_name,
            "buyer_category": bp.buyer_category,
            "district": b_user.district,
            "distance_km": dist_km,
            "match_score": score,
            "rating": bp.rating,
            "reasons": reasons,
        })

    matches.sort(key=lambda x: x["match_score"], reverse=True)
    return {"listing_id": listing.id, "crop_name": listing.crop_name, "ranked_buyers": matches}


@router.post("/buyer-requests", status_code=status.HTTP_201_CREATED)
def create_buyer_request(
    payload: BuyerRequestCreate,
    current_user: User = Depends(require_roles("buyer", "admin")),
    db: Session = Depends(get_db),
):
    req = BuyerRequest(
        buyer_id=current_user.id,
        listing_id=payload.listing_id,
        crop_name=payload.crop_name,
        required_quantity_kg=payload.required_quantity_kg,
        max_price_per_kg=payload.max_price_per_kg,
        preferred_grade=payload.preferred_grade,
        delivery_location=payload.delivery_location,
        latitude=current_user.latitude,
        longitude=current_user.longitude,
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return {"id": req.id, "status": req.status}


@router.get("/buyer-requests")
def list_buyer_requests(db: Session = Depends(get_db)):
    rows = db.query(BuyerRequest).order_by(BuyerRequest.id.desc()).all()
    out = []
    for r in rows:
        bp = db.query(BuyerProfile).filter(BuyerProfile.user_id == r.buyer_id).first()
        out.append({
            "id": r.id,
            "buyer_id": r.buyer_id,
            "company_name": bp.company_name if bp else "Buyer",
            "buyer_category": bp.buyer_category if bp else "wholesaler",
            "crop_name": r.crop_name,
            "required_quantity_kg": r.required_quantity_kg,
            "max_price_per_kg": r.max_price_per_kg,
            "preferred_grade": r.preferred_grade,
            "delivery_location": r.delivery_location,
            "status": r.status,
        })
    return out


@router.post("/negotiations")
def start_or_counter_negotiation(
    payload: NegotiationOffer,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    listing = db.query(CropListing).filter(CropListing.id == payload.listing_id).first()
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")

    neg = (
        db.query(Negotiation)
        .filter(
            Negotiation.listing_id == listing.id,
            Negotiation.buyer_id == (current_user.id if current_user.role == "buyer" else Negotiation.buyer_id),
            Negotiation.status.in_(["Pending", "Countered"]),
        )
        .first()
    )
    if not neg:
        if current_user.role != "buyer":
            raise HTTPException(status_code=400, detail="Buyer must initiate negotiation on a listing")
        neg = Negotiation(
            listing_id=listing.id,
            farmer_id=listing.farmer_id,
            buyer_id=current_user.id,
            offered_price_per_kg=payload.offered_price_per_kg,
            quantity_kg=min(payload.quantity_kg, listing.available_quantity_kg),
            last_actor_role=current_user.role,
            message=payload.message,
            history=[{
                "actor": current_user.full_name,
                "role": current_user.role,
                "price_per_kg": payload.offered_price_per_kg,
                "quantity_kg": payload.quantity_kg,
                "message": payload.message,
                "at": datetime.now(timezone.utc).isoformat(),
            }],
            status="Pending",
        )
        db.add(neg)
    else:
        neg.offered_price_per_kg = payload.offered_price_per_kg
        neg.quantity_kg = payload.quantity_kg
        neg.last_actor_role = current_user.role
        neg.message = payload.message
        neg.status = "Countered"
        hist = list(neg.history or [])
        hist.append({
            "actor": current_user.full_name,
            "role": current_user.role,
            "price_per_kg": payload.offered_price_per_kg,
            "quantity_kg": payload.quantity_kg,
            "message": payload.message,
            "at": datetime.now(timezone.utc).isoformat(),
        })
        neg.history = hist

    db.commit()
    db.refresh(neg)
    target_user = neg.farmer_id if current_user.id == neg.buyer_id else neg.buyer_id
    create_notification(
        db,
        user_id=target_user,
        title=f"New Price Offer for {listing.crop_name}",
        message=f"{current_user.full_name} offered ₹{payload.offered_price_per_kg}/kg for {payload.quantity_kg} kg.",
        category="buyer_offer",
        meta={"negotiation_id": neg.id, "listing_id": listing.id},
    )
    return {"negotiation_id": neg.id, "status": neg.status, "offered_price_per_kg": neg.offered_price_per_kg}


@router.get("/negotiations")
def list_negotiations(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(Negotiation)
    if current_user.role == "farmer":
        q = q.filter(Negotiation.farmer_id == current_user.id)
    elif current_user.role == "buyer":
        q = q.filter(Negotiation.buyer_id == current_user.id)
    rows = q.order_by(Negotiation.id.desc()).all()
    out = []
    for n in rows:
        listing = db.query(CropListing).filter(CropListing.id == n.listing_id).first()
        buyer = db.query(User).filter(User.id == n.buyer_id).first()
        farmer = db.query(User).filter(User.id == n.farmer_id).first()
        out.append({
            "id": n.id,
            "listing_id": n.listing_id,
            "crop_name": listing.crop_name if listing else "Crop",
            "farmer_name": farmer.full_name if farmer else "Farmer",
            "buyer_name": buyer.full_name if buyer else "Buyer",
            "offered_price_per_kg": n.offered_price_per_kg,
            "quantity_kg": n.quantity_kg,
            "status": n.status,
            "history": n.history,
        })
    return out


@router.post("/negotiations/{negotiation_id}/accept")
def accept_negotiation(
    negotiation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    neg = db.query(Negotiation).filter(Negotiation.id == negotiation_id).first()
    if not neg:
        raise HTTPException(status_code=404, detail="Negotiation not found")
    if current_user.id not in {neg.farmer_id, neg.buyer_id} and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized for this negotiation")

    neg.status = "Accepted"
    listing = db.query(CropListing).filter(CropListing.id == neg.listing_id).first()
    order = _create_order_internal(
        db=db,
        listing=listing,
        buyer_id=neg.buyer_id,
        quantity_kg=neg.quantity_kg,
        price_per_kg=neg.offered_price_per_kg,
    )
    create_notification(
        db,
        user_id=neg.buyer_id,
        title="Negotiation Accepted & Order Confirmed",
        message=f"Offer of ₹{neg.offered_price_per_kg}/kg for {listing.crop_name} accepted. Order {order.order_code} created.",
        category="order",
    )
    return {"status": "Accepted", "order_id": order.id, "order_code": order.order_code}


def _create_order_internal(
    db: Session,
    listing: CropListing,
    buyer_id: int,
    quantity_kg: float,
    price_per_kg: float,
) -> Order:
    qty = min(quantity_kg, listing.available_quantity_kg)
    if qty <= 0:
        raise HTTPException(status_code=400, detail="Insufficient produce quantity available")

    order_code = f"ORD-{secrets.token_hex(3).upper()}"
    batch_code = f"TRC-{secrets.token_hex(4).upper()}"
    total = round(qty * price_per_kg, 2)

    order = Order(
        order_code=order_code,
        listing_id=listing.id,
        farmer_id=listing.farmer_id,
        buyer_id=buyer_id,
        crop_name=listing.crop_name,
        quantity_kg=qty,
        agreed_price_per_kg=price_per_kg,
        total_amount_inr=total,
        status="Confirmed",
        payment_status="Pending",
        traceability_code=batch_code,
    )
    db.add(order)
    listing.available_quantity_kg = round(listing.available_quantity_kg - qty, 2)
    if listing.available_quantity_kg <= 0:
        listing.status = "Sold"
    db.flush()

    db.add(TraceabilityBatch(
        batch_code=batch_code,
        order_id=order.id,
        farmer_id=listing.farmer_id,
        crop_name=listing.crop_name,
        origin_district=f"{listing.location_district}, {listing.location_state}",
        harvest_date=listing.harvest_date,
        quality_grade=listing.quality_grade,
        handling_history=[
            {"event": "Harvested & Listed on AgroMind AI", "at": listing.created_at.isoformat()},
            {"event": f"Order {order_code} Confirmed", "at": datetime.now(timezone.utc).isoformat()},
        ],
        organic_claimed=False,
    ))
    db.add(HarvestRecord(
        farmer_id=listing.farmer_id,
        field_id=listing.field_id,
        crop_name=listing.crop_name,
        harvest_date=listing.harvest_date,
        quantity_kg=qty,
        revenue_inr=total,
    ))
    db.commit()
    db.refresh(order)
    return order


@router.get("/auctions")
def list_auctions(db: Session = Depends(get_db)):
    rows = db.query(ReverseAuction).order_by(ReverseAuction.id.desc()).all()
    out = []
    for a in rows:
        listing = db.query(CropListing).filter(CropListing.id == a.listing_id).first()
        bids = db.query(AuctionBid).filter(AuctionBid.auction_id == a.id).order_by(AuctionBid.bid_price_per_kg.desc()).all()
        bid_list = []
        for b in bids:
            bp = db.query(BuyerProfile).filter(BuyerProfile.user_id == b.buyer_id).first()
            bid_list.append({
                "id": b.id,
                "buyer_id": b.buyer_id,
                "buyer_name": bp.company_name if bp else f"Buyer #{b.buyer_id}",
                "bid_price_per_kg": b.bid_price_per_kg,
                "quantity_kg": b.quantity_kg,
                "notes": b.notes,
                "created_at": b.created_at.isoformat(),
            })
        out.append({
            "id": a.id,
            "listing_id": a.listing_id,
            "farmer_id": a.farmer_id,
            "crop_name": listing.crop_name if listing else "Crop",
            "available_quantity_kg": listing.available_quantity_kg if listing else 0,
            "location": f"{listing.location_district}, {listing.location_state}" if listing else "",
            "starting_min_price_per_kg": a.starting_min_price_per_kg,
            "highest_bid_per_kg": bid_list[0]["bid_price_per_kg"] if bid_list else a.starting_min_price_per_kg,
            "bids": bid_list,
            "ends_at": a.ends_at.isoformat(),
            "status": a.status,
        })
    return out


@router.post("/auctions/{auction_id}/bids", status_code=status.HTTP_201_CREATED)
async def place_auction_bid(
    auction_id: int,
    payload: AuctionBidCreate,
    current_user: User = Depends(require_roles("buyer", "admin")),
    db: Session = Depends(get_db),
):
    auc = db.query(ReverseAuction).filter(ReverseAuction.id == auction_id).first()
    if not auc or auc.status != "Open":
        raise HTTPException(status_code=400, detail="Auction not open")
    if payload.bid_price_per_kg < auc.starting_min_price_per_kg:
        raise HTTPException(status_code=400, detail=f"Bid must be at least ₹{auc.starting_min_price_per_kg}/kg")

    bid = AuctionBid(
        auction_id=auc.id,
        buyer_id=current_user.id,
        bid_price_per_kg=payload.bid_price_per_kg,
        quantity_kg=payload.quantity_kg,
        notes=payload.notes,
    )
    db.add(bid)
    db.commit()
    db.refresh(bid)

    await ws_manager.broadcast_room(
        f"auction_{auc.id}",
        {"type": "new_bid", "auction_id": auc.id, "bid_id": bid.id, "price_per_kg": bid.bid_price_per_kg, "quantity_kg": bid.quantity_kg},
    )
    create_notification(
        db,
        user_id=auc.farmer_id,
        title="New Competitive Bid Received",
        message=f"A buyer bid ₹{bid.bid_price_per_kg}/kg on your reverse auction #{auc.id}.",
        category="buyer_offer",
    )
    return {"bid_id": bid.id, "bid_price_per_kg": bid.bid_price_per_kg}


@router.post("/auctions/{auction_id}/award/{bid_id}")
def award_auction_bid(
    auction_id: int,
    bid_id: int,
    current_user: User = Depends(require_roles("farmer", "admin")),
    db: Session = Depends(get_db),
):
    auc = db.query(ReverseAuction).filter(ReverseAuction.id == auction_id).first()
    bid = db.query(AuctionBid).filter(AuctionBid.id == bid_id, AuctionBid.auction_id == auction_id).first()
    if not auc or not bid:
        raise HTTPException(status_code=404, detail="Auction or bid not found")
    if auc.farmer_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Only listing farmer can award this auction")

    auc.status = "Awarded"
    auc.winning_bid_id = bid.id
    listing = db.query(CropListing).filter(CropListing.id == auc.listing_id).first()
    order = _create_order_internal(db, listing, bid.buyer_id, bid.quantity_kg, bid.bid_price_per_kg)
    create_notification(
        db,
        user_id=bid.buyer_id,
        title="Reverse Auction Won!",
        message=f"Your bid of ₹{bid.bid_price_per_kg}/kg won auction #{auc.id}. Order {order.order_code} created.",
        category="order",
    )
    return {"status": "Awarded", "order_code": order.order_code}


@router.websocket("/auctions/{auction_id}/ws/{token}")
async def auction_ws(websocket: WebSocket, auction_id: int, token: str):
    try:
        decode_token(token)
    except Exception:
        await websocket.close(code=1008)
        return
    room = f"auction_{auction_id}"
    await ws_manager.connect_room(room, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect_room(room, websocket)


@router.get("/group-sell")
def list_group_pools(db: Session = Depends(get_db)):
    pools = db.query(GroupSellPool).order_by(GroupSellPool.id.desc()).all()
    out = []
    for p in pools:
        members = db.query(GroupSellMember).filter(GroupSellMember.pool_id == p.id).all()
        member_list = []
        for m in members:
            u = db.query(User).filter(User.id == m.farmer_id).first()
            member_list.append({
                "farmer_id": m.farmer_id,
                "farmer_name": u.full_name if u else "Farmer",
                "quantity_kg": m.quantity_kg,
                "consent_confirmed": m.consent_confirmed,
            })
        out.append({
            "id": p.id,
            "crop_name": p.crop_name,
            "target_quantity_kg": p.target_quantity_kg,
            "total_committed_kg": p.total_committed_kg,
            "target_price_per_kg": p.target_price_per_kg,
            "district": p.district,
            "state": p.state,
            "harvest_window": p.harvest_window,
            "status": p.status,
            "members": member_list,
        })
    return out


@router.post("/group-sell", status_code=status.HTTP_201_CREATED)
def create_group_pool(
    payload: GroupPoolCreate,
    current_user: User = Depends(require_roles("farmer", "admin")),
    db: Session = Depends(get_db),
):
    pool = GroupSellPool(
        creator_id=current_user.id,
        crop_name=payload.crop_name,
        target_quantity_kg=payload.target_quantity_kg,
        total_committed_kg=payload.initial_contribution_kg,
        target_price_per_kg=payload.target_price_per_kg,
        district=payload.district,
        state=payload.state,
        harvest_window=payload.harvest_window,
        status="ReadyForBuyers" if payload.initial_contribution_kg >= payload.target_quantity_kg else "Open",
    )
    db.add(pool)
    db.flush()
    db.add(GroupSellMember(pool_id=pool.id, farmer_id=current_user.id, quantity_kg=payload.initial_contribution_kg, consent_confirmed=True))
    db.commit()
    db.refresh(pool)
    return {"id": pool.id, "total_committed_kg": pool.total_committed_kg, "status": pool.status}


@router.post("/group-sell/{pool_id}/join")
def join_group_pool(
    pool_id: int,
    payload: GroupJoinRequest,
    current_user: User = Depends(require_roles("farmer")),
    db: Session = Depends(get_db),
):
    if not payload.consent_confirmed:
        raise HTTPException(status_code=400, detail="Explicit farmer consent is required to join a group selling pool")
    pool = db.query(GroupSellPool).filter(GroupSellPool.id == pool_id).first()
    if not pool:
        raise HTTPException(status_code=404, detail="Group pool not found")
    db.add(GroupSellMember(pool_id=pool.id, farmer_id=current_user.id, quantity_kg=payload.quantity_kg, consent_confirmed=True))
    pool.total_committed_kg = round(pool.total_committed_kg + payload.quantity_kg, 2)
    if pool.total_committed_kg >= pool.target_quantity_kg:
        pool.status = "ReadyForBuyers"
    db.commit()
    return {"pool_id": pool.id, "total_committed_kg": pool.total_committed_kg, "status": pool.status}


@router.post("/orders", status_code=status.HTTP_201_CREATED)
def create_direct_order(
    payload: OrderCreate,
    current_user: User = Depends(require_roles("buyer", "admin")),
    db: Session = Depends(get_db),
):
    listing = db.query(CropListing).filter(CropListing.id == payload.listing_id).first()
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    price = payload.agreed_price_per_kg or listing.expected_price_per_kg
    order = _create_order_internal(db, listing, current_user.id, payload.quantity_kg, price)
    create_notification(
        db,
        user_id=listing.farmer_id,
        title=f"New Confirmed Order {order.order_code}",
        message=f"Buyer ordered {order.quantity_kg} kg of {order.crop_name} for ₹{order.total_amount_inr}.",
        category="order",
    )
    return {"id": order.id, "order_code": order.order_code, "total_amount_inr": order.total_amount_inr, "traceability_code": order.traceability_code}


@router.get("/orders")
def list_orders(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(Order)
    if current_user.role == "farmer":
        q = q.filter(Order.farmer_id == current_user.id)
    elif current_user.role == "buyer":
        q = q.filter(Order.buyer_id == current_user.id)
    rows = q.order_by(Order.id.desc()).all()
    return [
        {
            "id": o.id,
            "order_code": o.order_code,
            "crop_name": o.crop_name,
            "quantity_kg": o.quantity_kg,
            "agreed_price_per_kg": o.agreed_price_per_kg,
            "total_amount_inr": o.total_amount_inr,
            "status": o.status,
            "payment_status": o.payment_status,
            "traceability_code": o.traceability_code,
            "created_at": o.created_at.isoformat(),
        }
        for o in rows
    ]


@router.post("/orders/{order_id}/pay-test")
def pay_order_test_mode(
    order_id: int,
    current_user: User = Depends(require_roles("buyer", "admin")),
    db: Session = Depends(get_db),
):
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    tx_ref = f"TESTTXN-{secrets.token_hex(4).upper()}"
    pay = Payment(
        order_id=order.id,
        payer_id=current_user.id,
        payee_id=order.farmer_id,
        amount_inr=order.total_amount_inr,
        payment_mode=settings.PAYMENT_MODE,
        transaction_ref=tx_ref,
        status="Simulated Success (Test Mode — Not Real Settlement)",
    )
    order.payment_status = "Test-Mode Paid"
    db.add(pay)
    db.commit()
    create_notification(
        db,
        user_id=order.farmer_id,
        title=f"Payment Simulated (Test Mode) — {order.order_code}",
        message=f"Test-mode payment {tx_ref} recorded for ₹{order.total_amount_inr}.",
        category="order",
    )
    return {"transaction_ref": tx_ref, "payment_mode": settings.PAYMENT_MODE, "status": pay.status}
