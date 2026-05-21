"""
Dead stock decay job - applies discount to aged inventory.
This job runs periodically to identify inventory over 30 days old
and apply a 10% discount.

COMPLEXITY_REQ_3: Dead stock decay with configurable rules
"""
from datetime import datetime, timedelta
from sqlmodel import Session, select
from models import InventoryItem, InventoryTransaction, Order, OrderStatus, Tenant
from database import create_db_and_tables, engine
from config import settings
import logging

logger = logging.getLogger(__name__)

# Configuration - can be customized per tenant
DECAY_DAYS_THRESHOLD = 30  # Inventory older than 30 days
DECAY_DISCOUNT_PERCENTAGE = 10.0  # Apply 10% discount
DECAY_CHECK_INTERVAL_HOURS = 72  # Run every 72 hours


def calculate_days_in_inventory(last_received_at: datetime) -> int:
    """Calculate days since inventory was last received"""
    if last_received_at is None:
        return 0
    return (datetime.utcnow() - last_received_at).days


def apply_dead_stock_decay():
    """
    Run decay job: identify old inventory and apply discount.
    This is called periodically by the scheduler.
    """
    from sqlmodel import Session
    from database import engine
    
    try:
        with Session(engine) as session:
            logger.info("Starting dead stock decay job...")
            
            # Find all active tenants
            tenants = session.exec(select(Tenant).where(Tenant.active == True)).all()
            
            total_items_processed = 0
            total_items_discounted = 0
            
            for tenant in tenants:
                # Find inventory items older than threshold that haven't been decayed recently
                items = session.exec(
                    select(InventoryItem).where(
                        InventoryItem.tenant_id == tenant.tenant_id,
                        InventoryItem.last_received_at != None
                    )
                ).all()
                
                for item in items:
                    days_old = calculate_days_in_inventory(item.last_received_at)
                    item.days_in_inventory = days_old
                    
                    # Apply decay if older than threshold and not already heavily discounted
                    if (days_old >= DECAY_DAYS_THRESHOLD and 
                        item.discount_percentage < DECAY_DISCOUNT_PERCENTAGE):
                        
                        old_discount = item.discount_percentage
                        item.discount_percentage = DECAY_DISCOUNT_PERCENTAGE
                        
                        # Create transaction record for audit trail
                        tx = InventoryTransaction(
                            tenant_id=tenant.tenant_id,
                            inventory_item_id=item.inventory_item_id,
                            user_id=None,  # System process
                            transaction_type="DECAY",
                            quantity_change=0.0,  # No quantity change, just price adjustment
                            previous_quantity=item.on_hand_quantity,
                            new_quantity=item.on_hand_quantity,
                            reference_type="decay",
                            notes=f"Dead stock decay: {days_old} days in inventory, applied {DECAY_DISCOUNT_PERCENTAGE}% discount"
                        )
                        session.add(tx)
                        
                        logger.info(
                            f"Tenant {tenant.tenant_id}: Applied decay to inventory item {item.inventory_item_id} "
                            f"({days_old} days old). Discount: {old_discount}% -> {DECAY_DISCOUNT_PERCENTAGE}%"
                        )
                        total_items_discounted += 1
                    
                    session.add(item)
                    total_items_processed += 1
                
                session.commit()
            
            logger.info(
                f"Dead stock decay job completed. "
                f"Processed: {total_items_processed} items, "
                f"Discounted: {total_items_discounted} items"
            )
            return {
                "status": "success",
                "items_processed": total_items_processed,
                "items_discounted": total_items_discounted,
                "timestamp": datetime.utcnow().isoformat()
            }
    
    except Exception as e:
        logger.error(f"Error running dead stock decay job: {str(e)}", exc_info=True)
        return {
            "status": "error",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }


def release_expired_reservations():
    """Release reserved quantities for orders whose checkout reservation TTL expired."""
    try:
        with Session(engine) as session:
            expired_orders = session.exec(
                select(Order).where(
                    Order.status == OrderStatus.reserved,
                    Order.reserved_expires_at != None,
                    Order.reserved_expires_at < datetime.utcnow(),
                )
            ).all()

            released_orders = 0
            released_units = 0.0
            for order in expired_orders:
                for line in order.order_lines:
                    inventory = session.exec(
                        select(InventoryItem)
                        .where(
                            InventoryItem.product_id == line.product_id,
                            InventoryItem.location_id == order.location_id,
                        )
                        .with_for_update()
                    ).first()
                    if inventory:
                        inventory.reserved_quantity = max(0.0, inventory.reserved_quantity - line.quantity)
                        inventory.updated_at = datetime.utcnow()
                        session.add(inventory)
                        released_units += line.quantity

                order.status = OrderStatus.cancelled
                order.reserved_expires_at = None
                order.updated_at = datetime.utcnow()
                session.add(order)
                released_orders += 1

            session.commit()
            return {
                "status": "success",
                "released_orders": released_orders,
                "released_units": released_units,
                "timestamp": datetime.utcnow().isoformat(),
            }
    except Exception as e:
        logger.error(f"Error releasing expired reservations: {str(e)}", exc_info=True)
        return {
            "status": "error",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat(),
        }


def start_scheduler():
    """Initialize and start the APScheduler background scheduler"""
    from apscheduler.schedulers.background import BackgroundScheduler

    scheduler = BackgroundScheduler()
    
    # Add decay job to run every DECAY_CHECK_INTERVAL_HOURS hours
    scheduler.add_job(
        apply_dead_stock_decay,
        'interval',
        hours=DECAY_CHECK_INTERVAL_HOURS,
        id='dead_stock_decay',
        name='Dead Stock Decay Job',
        replace_existing=True
    )
    scheduler.add_job(
        release_expired_reservations,
        'interval',
        minutes=5,
        id='release_expired_reservations',
        name='Release Expired Reservations Job',
        replace_existing=True
    )
    
    scheduler.start()
    logger.info(
        f"Background scheduler started. "
        f"Dead stock decay job will run every {DECAY_CHECK_INTERVAL_HOURS} hours."
    )
    
    return scheduler


# Manual trigger endpoint would call this
async def trigger_decay_job_manual() -> dict:
    """Manually trigger the decay job (for testing/admin)"""
    return apply_dead_stock_decay()


async def trigger_release_expired_reservations_manual() -> dict:
    """Manually release expired reservations (for testing/admin)."""
    return release_expired_reservations()
