from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


class EnumChatType(str, Enum):
    GLOBAL = "global"
    JOURNEY = "journey"


class EnumChatMessageType(str, Enum):
    TEXT = "text"
    VOICE = "voice"


class ChatMessageRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"


# -------- Request schema (permissive for migration) --------
class GetOrCreateChatRequest(BaseModel):
    chat_name: str
    chat_type: EnumChatType
    location: str
    currentLocation: str
    latitude: float
    longitude: float


class Chat(BaseModel):
    id: str
    created_at: str
    updated_at: str
    location: str
    chat_type: EnumChatType
    chat_name: str
    participants: List[str] = Field(default_factory=list)
    isHumanInteraction: bool


class GetOrCreateChatResponse(BaseModel):
    data: Chat
    isExisting: bool


class ChatMessageRequest(BaseModel):
    chat_id: str
    content: str
    image_url: Optional[str] = None
    current_city: Optional[str] = None
    chat_location: Optional[str] = None


class ChatMessageResponse(BaseModel):
    chat_id: str
    user_message_id: str
    assistant_message_id: str
    reply: str


class ImageChatMessageRequest(BaseModel):
    chatId: str
    content: str
    location: str
    currentLocation: str
    latitude: float
    longitude: float
    image_url: Optional[str] = None
    message_type: EnumChatMessageType = EnumChatMessageType.TEXT


class ImageChatMessageResponse(BaseModel):
    user_message_id: str
    assistant_message: Optional[str] = None
    assistant_message_id: Optional[str] = None


class AssistantConfig(BaseModel):
    finalInstructions: List[str]
    maxTokens: int
    model: str
    systemPrompt: str
    temperature: float
    topK: int
    top_p: float


class UserInstruction(BaseModel):
    createdAt: Optional[str] = None
    instruction: Optional[str] = None
    isDeleted: bool = False
    uid: Optional[str] = None


class KnowledgeBase(BaseModel):
    chapterId: str
    chat_type: str
    param: str


class Message(BaseModel):
    content: str
    created_at: str
    id: str
    imageUrl: Optional[str] = None
    location: Optional[str] = None
    role: str
    user_id: Optional[str] = None


class MessageCreate(BaseModel):
    """What the caller knows before saving; `id` and `created_at` are added on save."""

    content: str
    role: ChatMessageRole
    location: Optional[str] = None
    user_id: Optional[str] = None
    imageUrl: Optional[str] = None


class LocationSite(BaseModel):
    """Used for both `target_site` and each item of `nearby_sites`."""

    site_id: Optional[str] = None
    site_name: Optional[str] = None
    site_description: Optional[str] = None
    distance_km: Optional[float] = None
    prompt: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    location: Optional[str] = None
    services: List[str] = Field(default_factory=list)

    @field_validator("services", mode="before")
    @classmethod
    def _services_none_to_list(cls, v):
        return [] if v is None else v


class NearbyTrivia(BaseModel):
    id: Optional[str] = None
    title: Optional[str] = None
    content: Optional[str] = None
    distance: Optional[float] = None  # trivia uses `distance`, sites use `distance_km`
    tags: List[str] = Field(default_factory=list)

    @field_validator("tags", mode="before")
    @classmethod
    def _tags_none_to_list(cls, v):
        return [] if v is None else v


class LocationContext(BaseModel):
    """Read-only snapshot in `locationContext`, written by the existing function."""

    chatId: Optional[str] = None
    messageId: Optional[str] = None
    chat_type: Optional[str] = None
    location: Optional[str] = None
    user_location: Optional[str] = None
    within_1km: Optional[bool] = None
    target_site: Optional[LocationSite] = None  # null in global chats
    nearby_sites: List[LocationSite] = Field(default_factory=list)
    nearby_trivia: List[NearbyTrivia] = Field(default_factory=list)

    @field_validator("nearby_sites", "nearby_trivia", mode="before")
    @classmethod
    def _none_to_list(cls, v):
        return [] if v is None else v
