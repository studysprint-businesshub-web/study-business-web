from datetime import datetime, timezone, timedelta
from typing import List
import logging

logger = logging.getLogger(__name__)

class NotificationService:
    """Service for managing notifications"""
    
    @staticmethod
    async def create_notification(db, user_id: str, title: str, message: str, type: str, data: dict = None):
        """Create a notification for a user"""
        notification = {
            "id": str(__import__('uuid').uuid4()),
            "user_id": user_id,
            "title": title,
            "message": message,
            "type": type,
            "data": data or {},
            "read": False,
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        await db.notifications.insert_one(notification)
        return notification
    
    @staticmethod
    async def check_exam_reminders(db):
        """Check for upcoming exams and create reminders"""
        tomorrow = datetime.now(timezone.utc) + timedelta(days=1)
        exams = await db.exams.find({
            "date": {
                "$gte": datetime.now(timezone.utc).isoformat(),
                "$lte": tomorrow.isoformat()
            }
        }, {"_id": 0}).to_list(1000)
        
        for exam in exams:
            await NotificationService.create_notification(
                db,
                exam['user_id'],
                f"Exam Reminder: {exam['name']}",
                f"Your {exam['subject']} exam is tomorrow!",
                "exam_reminder",
                {"exam_id": exam['id']}
            )
    
    @staticmethod
    async def check_low_stock(db):
        """Check for low stock items and create alerts"""
        items = await db.inventory.find({}, {"_id": 0}).to_list(1000)
        
        for item in items:
            if item['quantity'] <= item['low_stock_alert']:
                await NotificationService.create_notification(
                    db,
                    item['user_id'],
                    "Low Stock Alert",
                    f"{item['name']} is running low! Current quantity: {item['quantity']}",
                    "low_stock",
                    {"item_id": item['id']}
                )
    
    @staticmethod
    async def check_pending_orders(db):
        """Check for pending orders and create reminders"""
        three_days_ago = datetime.now(timezone.utc) - timedelta(days=3)
        orders = await db.orders.find({
            "status": "pending",
            "created_at": {"$lte": three_days_ago.isoformat()}
        }, {"_id": 0}).to_list(1000)
        
        for order in orders:
            await NotificationService.create_notification(
                db,
                order['user_id'],
                "Pending Order Reminder",
                f"Order for {order['customer_name']} has been pending for 3+ days",
                "pending_order",
                {"order_id": order['id']}
            )
