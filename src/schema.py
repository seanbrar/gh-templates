from pydantic import BaseModel, Field
from enum import Enum


class Tone(str, Enum):
    formal = "formal"
    neutral = "neutral"
    casual = "casual"


class FrictionLevel(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


class Specificity(str, Enum):
    generic = "generic"
    project_specific = "project_specific"


class PRTemplateFeatures(BaseModel):
    """Extracted features from a GitHub Pull Request template."""

    # === Structural Metadata ===
    section_headings: list[str] = Field(
        description=(
            "List of section headings or headers found in the template, in order. "
            "Include headings marked with #, ##, ###, or **bold**. "
            "Use the exact text of the heading. "
            "If the template has no clear sections, return an empty list."
        )
    )

    section_count: int = Field(
        description="Number of distinct sections in the template. Count top-level sections only."
    )

    estimated_word_count: int = Field(
        description=(
            "Approximate word count of the entire template, including instructions, "
            "placeholders, and checklist items."
        )
    )

    has_checklist: bool = Field(
        description=(
            "True if the template contains a checklist (items marked with [ ] or [x] or - [ ]). "
            "False otherwise."
        )
    )

    checklist_item_count: int = Field(
        description="Number of checklist items. 0 if has_checklist is false."
    )

    has_placeholder_text: bool = Field(
        description=(
            "True if the template includes placeholder text for the contributor to replace, "
            "such as 'Describe your changes here' or '<!-- Please fill in -->'. "
            "False if the template only contains instructions or headings."
        )
    )

    # === Content Categories ===
    asks_for_description: bool = Field(
        description="True if the template asks the contributor to describe what the PR does."
    )

    asks_for_motivation: bool = Field(
        description=(
            "True if the template asks why this change is needed, "
            "the problem it solves, or the context behind it."
        )
    )

    asks_for_related_issues: bool = Field(
        description=(
            "True if the template asks for linked issues, ticket numbers, "
            "or references to related work (e.g., 'Fixes #123', 'Related to #456')."
        )
    )

    asks_for_testing: bool = Field(
        description=(
            "True if the template asks how the change was tested, "
            "requests test output, or asks the contributor to confirm tests pass."
        )
    )

    asks_for_screenshots: bool = Field(
        description="True if the template asks for screenshots, GIFs, or visual evidence of UI changes."
    )

    asks_for_breaking_changes: bool = Field(
        description=(
            "True if the template asks whether this PR introduces breaking changes, "
            "or asks the contributor to document breaking changes."
        )
    )

    asks_for_documentation: bool = Field(
        description=(
            "True if the template asks whether documentation has been updated, "
            "or reminds contributors to update docs."
        )
    )

    asks_for_change_type: bool = Field(
        description=(
            "True if the template asks the contributor to categorize the type of change "
            "(e.g., bug fix, feature, refactor, docs)."
        )
    )

    asks_for_reviewers_or_notes: bool = Field(
        description=(
            "True if the template asks for suggested reviewers, "
            "or specific notes/questions for reviewers."
        )
    )

    # === Checklist Details ===
    checklist_topics: list[str] = Field(
        description=(
            "List of topics covered by checklist items, described in 2-5 words each. "
            "Normalize to short phrases like: 'tests pass', 'docs updated', "
            "'breaking changes documented', 'self-review completed', 'linked issue', "
            "'code style followed', 'changelog updated', 'types added'. "
            "Use similar phrasing for similar concepts. "
            "Empty list if no checklist present."
        )
    )

    # === Bounded Judgments ===
    tone: Tone = Field(
        description=(
            "The overall tone of the template. "
            "'formal': Uses formal language, corporate or bureaucratic feel. "
            "'neutral': Professional but approachable, neither stiff nor casual. "
            "'casual': Friendly, uses contractions, may include emoji or humor."
        )
    )

    friction_level: FrictionLevel = Field(
        description=(
            "How much effort is required to fill out this template properly. "
            "'low': Can be completed in <2 minutes, minimal required fields. "
            "'medium': Requires 2-5 minutes, several sections to complete thoughtfully. "
            "'high': Requires >5 minutes, extensive documentation expected."
        )
    )

    specificity: Specificity = Field(
        description=(
            "Whether the template is generic or tailored to the specific project. "
            "'generic': Could apply to any software project, no project-specific references. "
            "'project_specific': References project-specific conventions, architecture, "
            "tools, or workflows."
        )
    )
