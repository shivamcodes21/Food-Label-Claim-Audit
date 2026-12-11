"""Profile: name, language and dietary profile (diet type, allergies, ingredients to avoid, health goals)."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app import database as db
from app.security import get_current_user

router = APIRouter(prefix="/api/users", tags=["Profile"])

DIETS = {"any", "vegetarian", "eggetarian", "vegan"}
CONDITIONS = {"diabetes", "high_bp", "heart", "weight"}


class ProfileIn(BaseModel):
    name: Optional[str] = None
    language: Optional[str] = None
    dietType: Optional[str] = None
    allergies: Optional[list[str]] = None
    avoidIngredients: Optional[list[str]] = None
    conditions: Optional[list[str]] = None


@router.get("/me")
def get_profile(user: dict = Depends(get_current_user)):
    return db.public_user(user)


@router.put("/me")
def update_profile(body: ProfileIn, user: dict = Depends(get_current_user)):
    if body.language is not None and body.language not in ("en", "hi", "mr"):
        raise HTTPException(400, "Language must be en, hi or mr.")
    if body.dietType is not None and body.dietType not in DIETS:
        raise HTTPException(400, f"Diet must be one of: {', '.join(sorted(DIETS))}.")
    conditions = [c for c in body.conditions if c in CONDITIONS] if body.conditions is not None else None
    updated = db.update_user(
        user["id"],
        name=body.name.strip() if body.name else None,
        language=body.language,
        diet_type=body.dietType,
        allergies=body.allergies,
        avoid_ingredients=body.avoidIngredients,
        conditions=conditions,
    )
    return db.public_user(updated)
