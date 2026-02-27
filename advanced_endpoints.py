from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional
from datetime import datetime, timezone
import uuid

advanced_router = APIRouter()

class Notification(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    title: str
    message: str
    type: str
    data: dict = {}
    read: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class Achievement(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    title: str
    description: str
    icon: str
    points: int
    earned_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class SharedNote(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    note_id: str
    owner_id: str
    shared_with_email: str
    can_edit: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class ShareNoteRequest(BaseModel):
    note_id: str
    email: str
    can_edit: bool = False

@advanced_router.get("/notifications", response_model=List[Notification])
async def get_notifications(current_user: dict, db):
    notifications = await db.notifications.find(
        {"user_id": current_user['user_id']},
        {"_id": 0}
    ).sort("created_at", -1).to_list(100)
    
    for notif in notifications:
        if isinstance(notif['created_at'], str):
            notif['created_at'] = datetime.fromisoformat(notif['created_at'])
    
    return notifications

@advanced_router.patch("/notifications/{notification_id}/read")
async def mark_notification_read(notification_id: str, current_user: dict, db):
    result = await db.notifications.update_one(
        {"id": notification_id, "user_id": current_user['user_id']},
        {"$set": {"read": True}}
    )
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="Notification not found")
    return {"success": True}

@advanced_router.get("/achievements", response_model=List[Achievement])
async def get_achievements(current_user: dict, db):
    achievements = await db.achievements.find(
        {"user_id": current_user['user_id']},
        {"_id": 0}
    ).to_list(100)
    
    for ach in achievements:
        if isinstance(ach['earned_at'], str):
            ach['earned_at'] = datetime.fromisoformat(ach['earned_at'])
    
    return achievements

@advanced_router.get("/student/stats")
async def get_student_stats(current_user: dict, db):
    if current_user['role'] != 'student':
        raise HTTPException(status_code=403, detail="Student only")
    
    assignments_count = await db.assignments.count_documents({"user_id": current_user['user_id']})
    ai_generated_count = await db.assignments.count_documents({"user_id": current_user['user_id'], "ai_generated": True})
    tasks_count = await db.study_tasks.count_documents({"user_id": current_user['user_id']})
    completed_tasks = await db.study_tasks.count_documents({"user_id": current_user['user_id'], "completed": True})
    notes_count = await db.notes.count_documents({"user_id": current_user['user_id']})
    flashcard_sets = await db.flashcards.count_documents({"user_id": current_user['user_id']})
    
    total_points = (assignments_count * 10) + (completed_tasks * 5) + (notes_count * 3)
    level = min(10, (total_points // 100) + 1)
    
    return {
        "assignments_count": assignments_count,
        "ai_generated_count": ai_generated_count,
        "tasks_count": tasks_count,
        "completed_tasks": completed_tasks,
        "notes_count": notes_count,
        "flashcard_sets": flashcard_sets,
        "total_points": total_points,
        "level": level,
        "next_level_points": level * 100
    }

@advanced_router.post("/student/notes/share")
async def share_note(request: ShareNoteRequest, current_user: dict, db):
    note = await db.notes.find_one({"id": request.note_id, "user_id": current_user['user_id']}, {"_id": 0})
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
    
    recipient = await db.users.find_one({"email": request.email}, {"_id": 0})
    if not recipient:
        raise HTTPException(status_code=404, detail="User not found")
    
    share_obj = SharedNote(
        note_id=request.note_id,
        owner_id=current_user['user_id'],
        shared_with_email=request.email,
        can_edit=request.can_edit
    )
    
    doc = share_obj.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.shared_notes.insert_one(doc)
    
    notif = Notification(
        user_id=recipient['id'],
        title="Note Shared With You",
        message=f"{current_user.get('name', 'Someone')} shared a note: {note['title']}",
        type="note_shared",
        data={"note_id": request.note_id, "owner_id": current_user['user_id']}
    )
    notif_doc = notif.model_dump()
    notif_doc['created_at'] = notif_doc['created_at'].isoformat()
    await db.notifications.insert_one(notif_doc)
    
    return {"success": True, "message": "Note shared successfully"}

@advanced_router.get("/student/notes/shared-with-me")
async def get_shared_notes(current_user: dict, db):
    user = await db.users.find_one({"id": current_user['user_id']}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    shares = await db.shared_notes.find({"shared_with_email": user['email']}, {"_id": 0}).to_list(100)
    
    notes = []
    for share in shares:
        note = await db.notes.find_one({"id": share['note_id']}, {"_id": 0})
        if note:
            owner = await db.users.find_one({"id": note['user_id']}, {"_id": 0})
            note['shared_by'] = owner['name'] if owner else "Unknown"
            note['can_edit'] = share['can_edit']
            notes.append(note)
    
    return notes

async def check_and_award_achievements(user_id: str, db):
    """Check if user earned any new achievements"""
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user or user['role'] != 'student':
        return
    
    existing = [a['title'] async for a in db.achievements.find({"user_id": user_id}, {"title": 1})]
    
    assignments_count = await db.assignments.count_documents({"user_id": user_id})
    if assignments_count >= 1 and "First Assignment" not in existing:
        ach = Achievement(
            user_id=user_id,
            title="First Assignment",
            description="Created your first assignment",
            icon="📝",
            points=10
        )
        doc = ach.model_dump()
        doc['earned_at'] = doc['earned_at'].isoformat()
        await db.achievements.insert_one(doc)
    
    if assignments_count >= 10 and "Assignment Master" not in existing:
        ach = Achievement(
            user_id=user_id,
            title="Assignment Master",
            description="Created 10 assignments",
            icon="🎓",
            points=50
        )
        doc = ach.model_dump()
        doc['earned_at'] = doc['earned_at'].isoformat()
        await db.achievements.insert_one(doc)
    
    completed_tasks = await db.study_tasks.count_documents({"user_id": user_id, "completed": True})
    if completed_tasks >= 5 and "Task Champion" not in existing:
        ach = Achievement(
            user_id=user_id,
            title="Task Champion",
            description="Completed 5 tasks",
            icon="✅",
            points=25
        )
        doc = ach.model_dump()
        doc['earned_at'] = doc['earned_at'].isoformat()
        await db.achievements.insert_one(doc)
