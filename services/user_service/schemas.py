from pydantic import BaseModel
from typing import List, Optional

class InteractionBase(BaseModel):
    track_id: int
    rating: int

class InteractionCreate(InteractionBase):
    pass

class Interaction(InteractionBase):
    id: int
    user_id: int

    class Config:
        from_attributes = True

class UserBase(BaseModel):
    username: str
    email: str

class UserCreate(UserBase):
    pass

class User(UserBase):
    id: int
    
    class Config:
        from_attributes = True
