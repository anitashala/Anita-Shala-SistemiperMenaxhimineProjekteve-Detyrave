from fastapi import APIRouter, Depends, Response

from app.db.database import get_db
from app.dependencies import get_current_user
from app.services import notification_service

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


@router.get("")
def list_notifications(db=Depends(get_db), user=Depends(get_current_user)):
    return notification_service.list_notifications(db, user)


@router.post("/read-all", status_code=204)
def mark_all_read(db=Depends(get_db), user=Depends(get_current_user)):
    notification_service.mark_all_read(db, user)
    return Response(status_code=204)


@router.post("/{notification_id}/read", status_code=204)
def mark_read(notification_id: int, db=Depends(get_db), user=Depends(get_current_user)):
    notification_service.mark_read(db, user, notification_id)
    return Response(status_code=204)
