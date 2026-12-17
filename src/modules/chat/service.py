from typing import Dict, List, Optional
import time

# import openai
from src.utils.openai_client import call_chat_completions, extract_message_content
from .model import (
    AssistantConfig,
    Chat,
    ChatMessageRequest,
    ChatMessageResponse,
    ChatMessageRole,
    EnumChatType,
    GetOrCreateChatRequest,
    GetOrCreateChatResponse,
    LocationSite,
    Message,
    MessageCreate,
    NearbyTrivia,
    UserInstruction,
    KnowledgeBase,
    LocationContext,
    ImageChatMessageRequest,
    ImageChatMessageResponse,
)
from ...config.settings import settings
from fastapi import HTTPException
from ...database.firebase import firebase_config
from ...database.collections import DatabaseCollections
from firebase_admin import firestore
from datetime import datetime, timedelta
import asyncio
import logging
import uuid

logger = logging.getLogger(__name__)


class ChatService:
    @staticmethod
    async def send_chat_image_message(
        params: ImageChatMessageRequest, user_id: str
    ) -> ImageChatMessageResponse:
        if not params.image_url:
            raise HTTPException(
                status_code=400, detail="Image URL is required for image messages."
            )

        def verify_and_get_context():
            db = firebase_config.db
            doc = db.collection(DatabaseCollections.CHATS).document(params.chatId).get()
            if not doc.exists:
                raise HTTPException(status_code=404, detail="Chat not found")
            if user_id not in ((doc.to_dict() or {}).get("participants") or []):
                raise HTTPException(
                    status_code=403, detail="User is not a participant in this chat"
                )
            return db

        db = await asyncio.to_thread(verify_and_get_context)

        def save_legacy_message(role, author, content, image_url, message_type=None):
            chat_ref = db.collection(DatabaseCollections.CHATS).document(params.chatId)
            msg_ref = chat_ref.collection(DatabaseCollections.MESSAGE).document()
            now = datetime.utcnow().isoformat(timespec="milliseconds") + "Z"
            data = {
                "id": msg_ref.id,
                "role": role,
                "user_id": author,
                "content": content,
                "created_at": now,
                "image_url": image_url,
                "location": params.location,
            }
            if message_type is not None:
                data["message_type"] = message_type
            batch = db.batch()
            batch.set(msg_ref, data)
            batch.update(chat_ref, {"updated_at": now})
            batch.commit()
            return msg_ref.id

        user_message_id = await asyncio.to_thread(
            save_legacy_message,
            "user",
            user_id,
            params.content,
            params.image_url,
            params.message_type.value,
        )

        def get_nearby_sites():
            docs = (
                db.collection(DatabaseCollections.LOCATION_CONTEXT)
                .where("chatId", "==", params.chatId)
                .order_by("created_at", direction=firestore.Query.DESCENDING)
                .limit(1)
                .stream()
            )
            doc = next(iter(docs), None)
            sites = (doc.to_dict() or {}).get("nearby_sites") if doc else None
            return (
                ", ".join(
                    f"{s.get('site_name') or 'Unknown'} with "
                    + (
                        f"{s['distance_km']:.1f} km"
                        if s.get("distance_km") is not None
                        else "N/A"
                    )
                    for s in (sites or [])
                )
                or "unknown"
            )

        nearby = await asyncio.to_thread(get_nearby_sites)
        payload = {
            "model": settings.OPENAI_MODEL,
            "messages": [
                {
                    "role": "system",
                    "content": f"The user is currently located at {params.currentLocation}, closest monuments are {nearby}.",
                },
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": params.content
                            or "What do you think about this image?",
                        },
                        {"type": "image_url", "image_url": {"url": params.image_url}},
                    ],
                },
            ],
            "max_tokens": 300,
            "temperature": 0.8,
            "top_p": 0.9,
        }
        response = await asyncio.to_thread(call_chat_completions, payload)
        reply = extract_message_content(response)
        assistant_id = None
        if reply:
            assistant_id = await asyncio.to_thread(
                save_legacy_message,
                "assistant",
                f"img_{response.get('id')}",
                reply,
                None,
            )
        return ImageChatMessageResponse(
            user_message_id=user_message_id,
            assistant_message=reply,
            assistant_message_id=assistant_id,
        )

    @staticmethod
    async def get_or_create_chat(
        params: GetOrCreateChatRequest, user_id: str
    ) -> GetOrCreateChatResponse:
        def sync_get_or_create() -> GetOrCreateChatResponse:
            db = firebase_config.db

            # --- 1. Timestamps -------------------------------------------------
            now = datetime.utcnow().isoformat() + "Z"
            six_months_ago = (datetime.utcnow() - timedelta(days=182)).isoformat() + "Z"

            # --- 2. Look for an existing, recent chat for this user ------------
            query = (
                db.collection(DatabaseCollections.CHATS)
                .where("chat_type", "==", params.chat_type.value)
                .where("chat_name", "==", params.chat_name)
                .where("location", "==", params.location)
                .where("participants", "array_contains", user_id)
                .where("updated_at", ">=", six_months_ago)
                .limit(1)
            )

            existing = next(iter(query.stream()), None)
            if existing is not None:
                data = existing.to_dict() or {}
                data.setdefault("id", existing.id)
                data.setdefault("isHumanInteraction", False)
                return GetOrCreateChatResponse(data=Chat(**data), isExisting=True)

            # --- 3. None found -> create a new chat ---------------------------
            # Use a UUID id to match existing chats (created by the old backend).
            chat_id = str(uuid.uuid4())
            chat_data = {
                "id": chat_id,
                "created_at": now,
                "updated_at": now,
                "location": params.location,
                "chat_type": params.chat_type.value,
                "chat_name": params.chat_name,
                "participants": [user_id],
                "isHumanInteraction": False,
            }
            db.collection(DatabaseCollections.CHATS).document(chat_id).set(chat_data)

            return GetOrCreateChatResponse(data=Chat(**chat_data), isExisting=False)

        return await asyncio.to_thread(sync_get_or_create)

    @staticmethod
    async def send_chat_message(
        params: ChatMessageRequest, user_id: str
    ) -> ChatMessageResponse:
        start = time.perf_counter()
        marks: Dict[str, int] = {}

        def mark(name: str) -> None:
            # milliseconds since the request started
            marks[name] = round((time.perf_counter() - start) * 1000)

        try:
            # 1. Load the chat (blocking Firestore call -> thread)
            chat = await asyncio.to_thread(ChatService.getChatData, params.chat_id)
            mark("chat_loaded")
            if chat is None:
                raise ValueError(f"Chat with id {params.chat_id} does not exist.")
            if user_id not in chat.participants:
                raise PermissionError("You are not a participant of this chat.")

            chat_type = chat.chat_type.value
            location = chat.location

            # 2. Independent lookups, run in parallel.
            #    gather returns results in the SAME order the calls are listed.
            (
                knowledge_data,
                assistant_config,
                cached_chunks,
                recent_messages,
                user_instructions,
                location_context,
            ) = await asyncio.gather(
                asyncio.to_thread(
                    ChatService.fetchKnowledgeBaseData, chat_type, chat.location
                ),
                asyncio.to_thread(ChatService.fetchAssistantConfig, chat_type),
                ChatService.fetch_cached_chunks(
                    chat_id=params.chat_id, user_id=user_id
                ),
                asyncio.to_thread(ChatService.fetch_user_last_message, params.chat_id),
                asyncio.to_thread(ChatService.fetch_user_instruction, user_id),
                asyncio.to_thread(ChatService.fetch_location_context, params.chat_id),
            )
            mark("context_loaded")

            logger.info(
                "context chat_id=%s type=%s knowledge=%s chunks=%d history=%d "
                "instructions=%d snapshot=%s within_1km=%s",
                chat.id,
                chat_type,
                knowledge_data is not None,
                len(cached_chunks),
                len(recent_messages),
                len(user_instructions),
                location_context is not None,
                location_context.within_1km if location_context else None,
            )
            if chat.chat_type == EnumChatType.JOURNEY and location_context is None:
                logger.warning("no location snapshot chat_id=%s", chat.id)

            messageData: List[Dict[str, str]] = []

            messageData.append(
                {"role": "system", "content": assistant_config.systemPrompt}
            )

            if assistant_config.finalInstructions:
                messageData.append(
                    {
                        "role": "system",
                        "content": "\n".join(assistant_config.finalInstructions),
                    }
                )

            target = location_context.target_site if location_context else None
            distance = target.distance_km if target else None
            within_1km = location_context.within_1km if location_context else None

            if chat.chat_type == EnumChatType.JOURNEY:
                monument_name = params.chat_location or chat.location
                if not monument_name:
                    raise ValueError("Journey monument is missing.")

                if within_1km is True:
                    trivia = ChatService.format_nearby_Trivia(
                        location_context.nearby_trivia
                    )
                    distance_text = (
                        f"{distance} km" if distance is not None else "unknown"
                    )
                    location_instruction = (
                        f"The user is near {monument_name}. "
                        f"Distance: {distance_text}. "
                        "Act as an on-site travel companion. "
                        f"Nearby sections include: {trivia}."
                    )
                elif within_1km is False:
                    distance_text = (
                        f"Last calculated distance: {distance} km. "
                        if distance is not None
                        else ""
                    )
                    location_instruction = (
                        f"The user was last reported as away from {monument_name}. "
                        f"{distance_text}"
                        "Help them explore remotely or plan a visit. "
                        "Do not assume they are physically at the monument."
                    )
                else:
                    location_instruction = (
                        f"The user is exploring {monument_name} through Kabir Journey Chat. "
                        "Their physical distance from the monument is unknown. "
                        "Do not assume they are near or away."
                    )

                messageData.append(
                    {
                        "role": "system",
                        "content": f"ACTIVE MONUMENT: {monument_name}. "
                        f"{location_instruction} "
                        "Keep the active monument as the primary conversation context.",
                    }
                )

                if cached_chunks:
                    messageData.append(
                        {
                            "role": "system",
                            "content": "Here are the top relevant cached snippets:\n"
                            + "\n".join(cached_chunks),
                        }
                    )

            else:  # global chat
                city = (
                    params.current_city
                    or (location_context.user_location if location_context else None)
                    or "an unknown location"
                )
                nearby = ChatService.format_nearby_sites(
                    location_context.nearby_sites if location_context else None
                )
                messageData.append(
                    {
                        "role": "system",
                        "content": f"The user is currently located at {city}, closest monuments are {nearby}.",
                    }
                )

                instructions = [
                    u.instruction for u in user_instructions if u.instruction
                ]
                if instructions:
                    messageData.append(
                        {
                            "role": "user",
                            "content": "User Instruction for kabir:\n"
                            + "\n".join(instructions),
                        }
                    )

            for m in recent_messages:
                messageData.append({"role": m.role, "content": m.content})

            if not params.image_url:
                messageData.append({"role": "user", "content": params.content})
            else:
                messageData.append(
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": params.content
                                or "What do you think about this image?",
                            },
                            {
                                "type": "image_url",
                                "image_url": {"url": params.image_url},
                            },
                        ],
                    }
                )

            mark("prompt_built")

            user_message = await asyncio.to_thread(
                ChatService.save_chat_message,
                chat.id,
                MessageCreate(
                    role=ChatMessageRole.USER,
                    content=params.content,
                    location=location,
                    user_id=user_id,
                    imageUrl=params.image_url or None,  # "" -> null
                ),
            )

            mark("user_saved")

            payload = {
                "model": assistant_config.model,
                "messages": messageData,
                "max_tokens": assistant_config.maxTokens,
                "temperature": assistant_config.temperature,
                "top_p": assistant_config.top_p,
            }

            llm_start = time.perf_counter()

            response = await asyncio.to_thread(call_chat_completions, payload)
            llm_ms = (time.perf_counter() - llm_start) * 1000
            mark("llm_done")

            reply = extract_message_content(response)

            if not reply:
                raise RuntimeError("OpenAI returned an empty reply.")

            assistant_message = await asyncio.to_thread(
                ChatService.save_chat_message,
                chat.id,
                MessageCreate(
                    role=ChatMessageRole.ASSISTANT, content=reply, location=location
                ),
            )
            mark("assistant_saved")

            logger.info(
                "message sent chat_id=%s user_msg=%s assistant_msg=%s llm_ms=%.0f usage=%s",
                chat.id,
                user_message.id,
                assistant_message.id,
                llm_ms,
                response.get("usage"),
            )
            return ChatMessageResponse(
                chat_id=chat.id,
                user_message_id=user_message.id,
                assistant_message_id=assistant_message.id,
                reply=reply,
            )
        finally:
            logger.info(
                "send_chat_message chat_id=%s has_image=%s took_ms=%.0f marks_ms=%s",
                params.chat_id,
                bool(params.image_url),
                (time.perf_counter() - start) * 1000,
                marks,
            )

    @staticmethod
    def save_chat_message(chat_id: str, message: MessageCreate) -> Message:
        now = datetime.utcnow().isoformat() + "Z"
        chat_ref = firebase_config.db.collection(DatabaseCollections.CHATS).document(
            chat_id
        )

        msg_ref = chat_ref.collection(DatabaseCollections.MESSAGE).document()

        data = {
            "id": msg_ref.id,
            "content": message.content,
            "created_at": now,
            "imageUrl": message.imageUrl,
            "location": message.location,
            "role": message.role.value,  # enum -> "user" / "assistant"
        }

        if message.user_id:  # assistant messages have no user_id
            data["user_id"] = message.user_id

        batch = firebase_config.db.batch()
        batch.set(msg_ref, data)
        batch.update(chat_ref, {"updated_at": now})
        batch.commit()

        return Message(**data)

    @staticmethod
    def getChatData(chat_id: str) -> Optional[Chat]:
        chat_doc = (
            firebase_config.db.collection(DatabaseCollections.CHATS)
            .document(chat_id)
            .get()
        )
        if not chat_doc.exists:
            return None
        data = chat_doc.to_dict() or {}
        data.setdefault("id", chat_doc.id)
        data.setdefault("isHumanInteraction", False)
        return Chat(**data)

    @staticmethod
    def get_user_current_location(user_id: str) -> Optional[Chat]:
        chat_doc = (
            firebase_config.db.collection(DatabaseCollections.USER_LOCATION)
            .where(user_id)
            .order_by("created_at", direction=firestore.Query.DESCENDING)
            .get()
        )
        if not chat_doc.exists:
            return None
        data = chat_doc.to_dict() or {}
        data.setdefault("id", chat_doc.id)
        data.setdefault("isHumanInteraction", False)
        return Chat(**data)

    @staticmethod
    def fetch_user_last_message(chat_id: str, limit: int = 10) -> List[Message]:
        docs = (
            firebase_config.db.collection(DatabaseCollections.CHATS)
            .document(chat_id)
            .collection(DatabaseCollections.MESSAGE)
            .order_by("created_at", direction=firestore.Query.DESCENDING)
            .limit(limit)
            .get()
        )

        messages: List[Message] = []
        for doc in docs:
            data = doc.to_dict() or {}
            data.setdefault("id", doc.id)
            messages.append(Message(**data))

        messages.reverse()  # oldest -> newest, the order the LLM expects
        return messages

    @staticmethod
    def fetchKnowledgeBaseData(chat_type: str, param: str) -> Optional[KnowledgeBase]:
        docs = (
            firebase_config.db.collection(DatabaseCollections.KNOWLEDGE_BASE)
            .where("chat_type", "==", chat_type)
            .where("param", "==", param)
            .limit(1)
            .get()
        )
        if not docs:
            return None  # no entry for this place is a normal case, so don't raise
        return KnowledgeBase(**(docs[0].to_dict() or {}))

    @staticmethod
    def fetchAssistantConfig(chat_type: str) -> AssistantConfig:
        key = ChatService._assistant_config_key(chat_type)
        if not key:
            raise ValueError(f"No assistant configured for chat type '{chat_type}'.")

        doc = (
            firebase_config.db.collection(DatabaseCollections.ASSISTANT_CONFIG)
            .document(key)
            .get()
        )
        if not doc.exists:
            raise ValueError(f"Assistant configuration '{key}' does not exist.")
        return AssistantConfig(**(doc.to_dict() or {}))

    @staticmethod
    async def fetch_cached_chunks(
        chat_id: str, user_id: str, top_k: int = 5
    ) -> List[str]:
        def query(source_type: str, source_id: str) -> List[str]:
            docs = (
                firebase_config.db.collection(DatabaseCollections.CACHED_CHUNKS)
                .where("sourceType", "==", source_type)
                .where("sourceId", "==", source_id)
                .order_by("createdAt", direction=firestore.Query.DESCENDING)
                .limit(top_k)
                .get()
            )
            texts = [(doc.to_dict() or {}).get("text") for doc in docs]
            return [t for t in texts if t]

        history, location = await asyncio.gather(
            asyncio.to_thread(query, "history", chat_id),
            asyncio.to_thread(query, "location", user_id),
        )
        return [*history, *location]

    @staticmethod
    def fetch_user_instruction(user_id: str) -> List[UserInstruction]:
        docs = (
            firebase_config.db.collection(DatabaseCollections.USER_INSTRUCTION)
            .where("uid", "==", user_id)
            .where("isDeleted", "==", False)
            .order_by("createdAt", direction=firestore.Query.DESCENDING)
            .limit(5)
            .get()
        )
        # Having no instructions is normal, so return [] instead of raising
        return [UserInstruction(**(doc.to_dict() or {})) for doc in docs]

    @staticmethod
    def fetch_location_context(chat_id: str) -> Optional[LocationContext]:
        docs = (
            firebase_config.db.collection(DatabaseCollections.LOCATION_CONTEXT)
            .where("chatId", "==", chat_id)
            .order_by("created_at", direction=firestore.Query.DESCENDING)
            .limit(1)
            .get()
        )
        if not docs:
            return None
        return LocationContext(**(docs[0].to_dict() or {}))

    @staticmethod
    def _assistant_config_key(chat_type: str) -> str:
        match chat_type:
            case "global":
                return "global_kabir"
            case "journey":
                return "tour_guide_kabir"
            case _:
                return ""

    @staticmethod
    def format_nearby_sites(sites: Optional[List[LocationSite]]) -> str:
        if not sites:
            return "unknown"

        parts = []
        for s in sites:
            name = s.site_name or "Unknown"
            dist = f"{s.distance_km:.1f} km" if s.distance_km is not None else "N/A"
            parts.append(f"{name} with {dist}")
        return ", ".join(parts)

    @staticmethod
    def format_nearby_Trivia(trivia: Optional[List[NearbyTrivia]]) -> str:
        if not trivia:
            return "none"

        parts = []
        for t in trivia:
            name = t.title or t.id or "Unknown"
            dist = (
                f"{t.distance:.2f} km away"
                if t.distance is not None
                else "distance unknown"
            )
            parts.append(f"{name} ({dist})")
        return ", ".join(parts)
