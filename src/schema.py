from typing import Literal, Optional
from pydantic import BaseModel, Field, ValidationError, model_validator

# Les 8 labels du cours : le modèle ne peut pas en inventer un 9e
Label = Literal["billing", "delivery", "returns_refunds", "account",
                "seller", "product", "information", "other"]

# Sous ce seuil de confiance, le modèle doit donner un second label
LOW_CONFIDENCE = 0.7


def check_rules(record):
    """Règles qu'un JSON schema ne peut pas exprimer.
    Le message d'erreur est renvoyé tel quel au modèle lors du re-prompt :
    il doit dire quoi corriger."""
    if record.second_label is not None and record.second_label == record.label:
        raise ValueError(
            f"second_label repeats the label '{record.label}'. "
            "Give a DIFFERENT label that also fits, or null")
    if record.confidence < LOW_CONFIDENCE and record.second_label is None:
        raise ValueError(
            f"confidence is {record.confidence}, below {LOW_CONFIDENCE}, but second_label is null. "
            "When you are unsure, set second_label to the other label you hesitated with")
    return record


class Route(BaseModel):
    """Réponse pour le zero-shot et le few-shot."""
    label: Label = Field(description="the team this message should go to")
    # ge/le : pas montrés au modèle par les structured outputs, vérifiés par Pydantic après l'appel
    confidence: float = Field(ge=0, le=1, description="how sure you are of the label, from 0 to 1")
    # Optional sans valeur par défaut : champ obligatoire, mais null autorisé
    second_label: Optional[Label] = Field(
        description="another label that also fits, or null; required when confidence is below 0.7")

    @model_validator(mode="after")
    def rules(self):
        return check_rules(self)


class RouteWithReasoning(BaseModel):
    """Réponse pour le chain-of-thought. reasoning vient EN PREMIER : les champs sont générés
    dans cet ordre, donc le modèle raisonne avant de choisir le label (leçon 1, section 3)."""
    reasoning: str = Field(description="what the customer wants, which labels could fit, why one wins; at most three short sentences")
    label: Label = Field(description="the team this message should go to")
    confidence: float = Field(ge=0, le=1, description="how sure you are of the label, from 0 to 1")
    second_label: Optional[Label] = Field(
        description="another label that also fits, or null; required when confidence is below 0.7")

    @model_validator(mode="after")
    def rules(self):
        if len(self.reasoning.split()) > 80:
            raise ValueError("reasoning is too long. Keep it under 80 words: three short sentences")
        return check_rules(self)


# Quel schéma pour quelle stratégie de prompt
SCHEMA_FOR = {"zero_shot": Route, "few_shot": Route, "cot": RouteWithReasoning}


def validate_answer(text, strategy):
    """Texte JSON du modèle -> record vérifié. Lève ValidationError si une règle est cassée."""
    return SCHEMA_FOR[strategy].model_validate_json(text)


def error_message(e: ValidationError):
    """Tous les messages d'erreur réunis : c'est ce que le re-prompt renvoie au modèle."""
    return "; ".join(err["msg"] for err in e.errors())