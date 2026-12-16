from fastapi import APIRouter, Request, Depends, HTTPException, status
from pydantic import ValidationError
from .model import (
    ChatMessageRequest,
    ChatMessageResponse,
    GetOrCreateChatRequest,
    GetOrCreateChatResponse,
    ImageChatMessageRequest,
    ImageChatMessageResponse,
)
from .service import ChatService
from ...core.schemas import GenericResponse, success_response
from ...database.firebase import verify_header_token
from ...utils.location import store_user_location
import logging

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/chat",
    tags=["Chat"],
)


@router.post(
    "/send-image-message",
    response_model=GenericResponse[ImageChatMessageResponse],
    status_code=status.HTTP_200_OK,
)
async def send_chat_image_message(
    request: Request,
    body: ImageChatMessageRequest,
    uid: str = Depends(verify_header_token),
):
    try:
        result = await ChatService.send_chat_image_message(body, user_id=uid)
        await store_user_location(
            user_id=uid, latitude=body.latitude, longitude=body.longitude,
            location=body.currentLocation,
        )
        return success_response(request=request, data=result)
    except HTTPException:
        raise
    except Exception:
        logger.exception("send_chat_image_message failed chat_id=%s", body.chatId)
        raise HTTPException(status_code=500, detail="Failed to send image message")


@router.post(
    "/get-or-create",
    response_model=GenericResponse[GetOrCreateChatResponse],
    status_code=status.HTTP_200_OK,
)
async def get_or_create_chat(
    request: Request,
    body: GetOrCreateChatRequest,
    uid: str = Depends(verify_header_token),
):
    """
    Return the authenticated user's existing chat (same chat_type, chat_name
    and location, updated within the last 6 months) or create a new one.
    """
    try:
        result = await ChatService.get_or_create_chat(body, user_id=uid)

        # Persist the user's latest location (best-effort, won't break the response).
        await store_user_location(
            user_id=uid,
            latitude=body.latitude,
            longitude=body.longitude,
            location=body.currentLocation,
        )

        return success_response(request=request, data=result)
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except Exception as e:
        logger.error(f"Endpoint Error (get_or_create_chat): {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get or create chat: {str(e)}",
        )


@router.post(
    "/send-message",
    response_model=GenericResponse[ChatMessageResponse],
    status_code=status.HTTP_201_CREATED,
)
async def send_chat_message(
    request: Request,
    body: ChatMessageRequest,
    uid: str = Depends(verify_header_token),
):
    """
    Send a chat message to the specified chat.
    """
    try:
        result = await ChatService.send_chat_message(body, user_id=uid)
        return success_response(request=request, data=result)
    except ValidationError:  # bad stored data; must come before ValueError
        logger.exception("send_chat_message invalid data chat_id=%s", body.chat_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to send message",
        )
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except PermissionError as pe:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(pe))
    except Exception:
        logger.exception("send_chat_message failed chat_id=%s", body.chat_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to send message",
        )
