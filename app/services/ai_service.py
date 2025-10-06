"""AI service for generating patient summaries using HuggingFace models."""

from datetime import datetime, timezone
from typing import Dict, List, Optional, Any

import torch
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

from app.config import settings
from app.logging_config import get_logger
from app.models import Patient, PatientNote
from app.schemas import PatientSummaryRequest

logger = get_logger(__name__)


class AIService:
    """Service for AI-powered patient summary generation."""

    def __init__(self):
        self.model = None
        self.tokenizer = None
        self.device = None
        self._load_models()

    def _load_models(self) -> None:
        """Load HuggingFace T5 model for summarization."""
        if settings.disable_ai_model:
            logger.info("AI model loading disabled via config")
            return

        try:
            # Use the FLAN-T5 model which is a seq2seq model designed for instruction following
            logger.info("Loading AI model", model=settings.hf_model_name)

            self.tokenizer = AutoTokenizer.from_pretrained(settings.hf_model_name)
            self.model = AutoModelForSeq2SeqLM.from_pretrained(
                settings.hf_model_name,
                dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
                device_map="auto" if torch.cuda.is_available() else None,
            )

            self.device = "cuda" if torch.cuda.is_available() else "cpu"
            if not torch.cuda.is_available():
                self.model = self.model.to(self.device)

            logger.info("AI model loaded successfully", model=settings.hf_model_name, device=self.device)

        except Exception as e:
            logger.error("Failed to load AI models", error=str(e))
            self.model = None
            self.tokenizer = None
            self.device = None

    @staticmethod
    def extract_soap_data(note_content: str) -> Dict[str, str]:
        """Extract structured SOAP data from note content."""
        soap_sections = {
            "subjective": "",
            "objective": "",
            "assessment": "",
            "plan": ""
        }

        # Simple regex-based extraction
        import re

        # Extract Subjective
        s_match = re.search(r'S:\s*(.*?)(?=O:|$)', note_content, re.DOTALL | re.IGNORECASE)
        if s_match:
            soap_sections["subjective"] = s_match.group(1).strip()

        # Extract Objective
        o_match = re.search(r'O:\s*(.*?)(?=A:|$)', note_content, re.DOTALL | re.IGNORECASE)
        if o_match:
            soap_sections["objective"] = o_match.group(1).strip()

        # Extract Assessment
        a_match = re.search(r'A:\s*(.*?)(?=P:|$)', note_content, re.DOTALL | re.IGNORECASE)
        if a_match:
            soap_sections["assessment"] = a_match.group(1).strip()

        # Extract Plan
        p_match = re.search(r'P:\s*(.*?)(?=Signed:|$)', note_content, re.DOTALL | re.IGNORECASE)
        if p_match:
            soap_sections["plan"] = p_match.group(1).strip()

        logger.debug("SOAP extraction complete",
                     has_subjective=bool(soap_sections["subjective"]),
                     has_objective=bool(soap_sections["objective"]),
                     has_assessment=bool(soap_sections["assessment"]),
                     has_plan=bool(soap_sections["plan"]))

        return soap_sections

    @staticmethod
    def extract_vital_signs(note_content: str) -> Dict[str, Any]:
        """Extract vital signs from note content."""
        vitals = {}

        import re

        # Blood pressure
        bp_match = re.search(r'BP:\s*(\d+/\d+)\s*mmHg', note_content)
        if bp_match:
            vitals["blood_pressure"] = bp_match.group(1)

        # Heart rate
        hr_match = re.search(r'HR:\s*(\d+)\s*bpm', note_content)
        if hr_match:
            vitals["heart_rate"] = int(hr_match.group(1))

        # Temperature
        temp_match = re.search(r'Temp:\s*(\d+\.?\d*)\s*°F', note_content)
        if temp_match:
            vitals["temperature"] = float(temp_match.group(1))

        # Weight
        weight_match = re.search(r'Wt:\s*(\d+\.?\d*)\s*lbs', note_content)
        if weight_match:
            vitals["weight"] = float(weight_match.group(1))

        logger.debug("Vital signs extraction complete", vitals_found=list(vitals.keys()))

        return vitals

    def generate_patient_summary(
            self,
            patient: Patient,
            notes: List[PatientNote],
            request: PatientSummaryRequest
    ) -> Dict[str, Any]:
        """Generate a comprehensive patient summary."""

        logger.info(
            "Generating patient summary",
            patient_id=str(patient.id),
            audience=request.audience,
            note_count=len(notes)
        )

        # Create a patient heading
        patient_heading = self._create_patient_heading(patient)

        # Generate summary text based on audience
        summary_text = self._generate_summary_text(patient, notes, request)

        return {
            "patient_id": patient.id,
            "patient_heading": patient_heading,
            "summary_text": summary_text,
            "audience": request.audience,
            "generated_at": datetime.now(timezone.utc),
            "note_count": len(notes)
        }

    @staticmethod
    def _create_patient_heading(patient: Patient) -> str:
        """Create a patient heading with basic identifiers."""
        heading_parts = [
            f"Patient: {patient.first_name} {patient.last_name}",
            f"MRN: {patient.medical_record_number}",
            f"Age: {patient.age} years",
            f"DOB: {patient.date_of_birth.strftime('%Y-%m-%d')}"
        ]

        if patient.gender:
            heading_parts.append(f"Gender: {patient.gender}")

        if patient.bmi:
            heading_parts.append(f"BMI: {patient.bmi:.1f}")

        return " | ".join(heading_parts)

    def _generate_summary_text(
            self,
            patient: Patient,
            notes: List[PatientNote],
            request: PatientSummaryRequest
    ) -> str:
        """Generate summary text tailored to the audience."""

        # Prepare context data
        context_data = self._prepare_context_data(patient, notes, request)

        # Try AI generation if enabled and the model is loaded
        if settings.use_ai_summary and self.model and self.tokenizer:
            try:
                summary = self._generate_with_t5_model(context_data, request.audience, request.max_length)
                if summary and len(summary) > 50:  # Ensure meaningful output
                    return summary
                else:
                    logger.warning("AI generated insufficient content, using fallback")
            except Exception as e:
                logger.error("AI generation failed, using fallback", error=str(e))

        # Use rule-based fallback
        summary = self._generate_fallback_summary(context_data, request.audience)
        return summary

    @staticmethod
    def _prepare_context_data(
            patient: Patient,
            notes: List[PatientNote],
            request: PatientSummaryRequest
    ) -> Dict[str, Any]:
        """Prepare context data for summary generation."""

        context = {
            "patient": {
                "name": f"{patient.first_name} {patient.last_name}",
                "age": patient.age,
                "gender": patient.gender,
                "allergies": patient.allergies or [],
                "chronic_conditions": patient.chronic_conditions or [],
                "current_medications": patient.current_medications or {}
            },
            "notes": []
        }

        logger.debug(
            "Preparing context data",
            patient_id=str(patient.id),
            note_count=len(notes),
            allergy_count=len(context["patient"]["allergies"]),
            condition_count=len(context["patient"]["chronic_conditions"])
        )

        # Process notes
        for note in sorted(notes, key=lambda x: x.encounter_date):
            note_data = {
                "date": note.encounter_date.strftime("%Y-%m-%d"),
                "type": note.note_type,
                "signed_by": note.signed_by,
                "department": note.department,
                "chief_complaint": note.chief_complaint,
                "content": note.content[:500] + "..." if len(note.content) > 500 else note.content
            }

            if note.vital_signs and request.include_vitals:
                note_data["vital_signs"] = note.vital_signs

            if note.diagnoses and request.include_diagnoses:
                note_data["diagnoses"] = note.diagnoses

            if note.medications_prescribed and request.include_medications:
                note_data["medications"] = note.medications_prescribed

            context["notes"].append(note_data)

        logger.debug("Context data prepared", total_notes=len(context["notes"]))

        return context

    @staticmethod
    def _create_audience_prompt(context_data: Dict[str, Any], audience: str) -> str:
        """Create a prompt tailored to the specific audience."""

        audience_instructions = {
            "clinical": (
                "Generate a clinical summary focusing on medical facts, "
                "diagnoses, medications, and treatment plans. Use medical terminology."
            ),
            "family": (
                "Generate a family-friendly summary using plain language. "
                "Focus on patient comfort, recovery, and what family can do to help."
            ),
            "insurance": (
                "Generate a summary focusing on procedures, billing codes, "
                "length of stay, and resource utilization for insurance purposes."
            ),
            "emergency": (
                "Generate a concise emergency summary with critical information: "
                "allergies, current medications, vital signs, and recent changes."
            ),
            "specialist": (
                "Generate a specialist-focused summary highlighting relevant "
                "history, previous consultations, and specific questions for the specialist."
            )
        }

        instruction = audience_instructions.get(audience, audience_instructions["clinical"])

        allergies = ', '.join(context_data['patient']['allergies']) \
            if context_data['patient']['allergies'] else 'None known'
        conditions = ', '.join(context_data['patient']['chronic_conditions']) \
            if context_data['patient']['chronic_conditions'] else 'None'

        prompt = f"""
        {instruction}

        Patient Information:
        - Name: {context_data['patient']['name']}
        - Age: {context_data['patient']['age']}
        - Gender: {context_data['patient']['gender']}
        - Allergies: {allergies}
        - Chronic Conditions: {conditions}

        Medical Notes Summary:
        """

        for note in context_data['notes']:
            prompt += f"\n- {note['date']} ({note['type']}): {note['content']}"

        prompt += "\n\nGenerate a comprehensive summary:"

        return prompt

    def _generate_with_t5_model(
            self,
            context_data: Dict[str, Any],
            audience: str,
            max_length: Optional[int] = None
    ) -> str:
        """Generate summary using the T5/FLAN-T5 model."""
        try:
            # Create an instruction-based prompt for T5
            prompt = self._create_t5_prompt(context_data, audience)

            logger.info("Generating T5 summary", audience=audience, prompt_length=len(prompt))
            logger.debug("T5 prompt created", prompt_preview=prompt[:200])

            # Encode input
            inputs = self.tokenizer(
                prompt,
                return_tensors="pt",
                max_length=512,
                truncation=True,
                padding=False
            ).to(self.device)

            # Generate summary with T5
            logger.debug(
                "Starting T5 generation",
                max_length=max_length or 300,
                num_beams=4,
                no_repeat_ngram_size=3,
                early_stopping=True
            )
            outputs = self.model.generate(
                **inputs,
                max_length=max_length or 300,
                min_length=50,
                num_beams=4,  # Beam search for better quality
                early_stopping=True,
                no_repeat_ngram_size=3,  # Avoid repetition
                temperature=0.8,
            )

            # Decode the generated summary
            summary = self.tokenizer.decode(outputs[0], skip_special_tokens=True)
            summary = summary.strip()

            logger.info("T5 summary generated", length=len(summary))

            return summary

        except Exception as e:
            logger.error("Error generating T5 summary", error=str(e))
            raise

    @staticmethod
    def _create_t5_prompt(context_data: Dict[str, Any], audience: str) -> str:
        """Create a concise prompt for the T5 model."""

        patient = context_data["patient"]
        notes = context_data["notes"]

        # Audience-specific instructions
        audience_instructions = {
            "clinical": (
                "Summarize this patient's medical history for healthcare providers. "
                "Focus on diagnoses, medications, and treatment plans."
            ),
            "family": "Summarize this patient's medical situation in simple terms for family members.",
            "emergency": "Provide critical medical information: allergies, current medications, and recent conditions.",
            "insurance": "Summarize medical encounters, procedures, and treatments for insurance review.",
            "specialist": "Summarize relevant medical history for specialist consultation."
        }

        instruction = audience_instructions.get(audience, audience_instructions["clinical"])

        # Build concise patient info
        patient_info = f"Patient: {patient['name']}, {patient['age']} years old"

        if patient["allergies"]:
            patient_info += f". Allergies: {', '.join(patient['allergies'][:3])}"

        if patient["chronic_conditions"]:
            patient_info += f". Conditions: {', '.join(patient['chronic_conditions'][:3])}"

        # Summarize recent notes (last 3)
        notes_summary = []
        for note in notes[-3:]:
            note_text = f"{note['date']} - {note['type']}"
            if note.get('chief_complaint'):
                note_text += f": {note['chief_complaint']}"
            if note.get('diagnoses'):
                note_text += f". Diagnosed: {', '.join(note['diagnoses'][:2])}"
            notes_summary.append(note_text)

        notes_text = ". ".join(notes_summary)

        # Construct T5 prompt
        prompt = f"{instruction}\n\n{patient_info}.\n\nRecent encounters: {notes_text}"

        return prompt

    @staticmethod
    def _add_audience_intro(summary_parts: List[str], patient: Dict[str, Any], audience: str) -> None:
        """Add audience-specific introduction to the summary."""
        if audience == "clinical":
            summary_parts.extend([
                "CLINICAL SUMMARY",
                f"Patient: {patient['name']}, {patient['age']}-year-old {patient['gender'] or 'patient'}"
            ])
        elif audience == "family":
            summary_parts.extend([
                "PATIENT CARE SUMMARY",
                f"This summary is for {patient['name']}'s family and caregivers."
            ])
        elif audience == "emergency":
            summary_parts.extend([
                f"EMERGENCY SUMMARY - {patient['name']}",
                f"Age: {patient['age']} | Gender: {patient['gender']}"
            ])
        elif audience == "insurance":
            summary_parts.extend([
                "INSURANCE SUMMARY",
                f"Patient: {patient['name']} | Age: {patient['age']}"
            ])
        elif audience == "specialist":
            summary_parts.extend([
                "SPECIALIST REFERRAL SUMMARY",
                f"Patient: {patient['name']}, {patient['age']}-year-old {patient['gender'] or 'patient'}"
            ])
        summary_parts.append("")

    @staticmethod
    def _add_patient_allergies(summary_parts: List[str], patient: Dict[str, Any]) -> None:
        """Add patient allergies to the summary."""
        if patient["allergies"]:
            summary_parts.append(f"ALLERGIES: {', '.join(patient['allergies'])}")
        else:
            summary_parts.append("ALLERGIES: No known drug allergies")

    @staticmethod
    def _add_medications(summary_parts: List[str], patient: Dict[str, Any]) -> None:
        """Add current medications to the summary."""
        if patient["current_medications"]:
            summary_parts.append("\nCURRENT MEDICATIONS:")
            for med, details in patient["current_medications"].items():
                if isinstance(details, dict):
                    summary_parts.append(
                        f"  • {med}: {details.get('dose', 'N/A')} {details.get('frequency', '')}"
                    )
                else:
                    summary_parts.append(f"  • {med}")

    @staticmethod
    def _add_chronic_conditions(summary_parts: List[str], patient: Dict[str, Any]) -> None:
        """Add chronic conditions to the summary."""
        if patient["chronic_conditions"]:
            summary_parts.append("\nCHRONIC CONDITIONS:")
            for condition in patient["chronic_conditions"]:
                summary_parts.append(f"  • {condition}")

    @staticmethod
    def _add_recent_encounters(summary_parts: List[str], notes: List[Dict[str, Any]]) -> None:
        """Add recent encounters to the summary."""
        if not notes:
            return

        summary_parts.append(f"\nRECENT ENCOUNTERS ({len(notes)} total):")
        for note in notes[-5:]:  # Show the last 5 notes
            summary_parts.append(f"\n[{note['date']}] {note['type'].upper()}")
            if 'chief_complaint' in note:
                summary_parts.append(f"  Chief Complaint: {note['chief_complaint']}")
            if 'signed_by' in note:
                dept = note.get('department', 'N/A')
                summary_parts.append(f"  Provider: {note['signed_by']}, {dept}")
            if 'diagnoses' in note and note['diagnoses']:
                summary_parts.append(f"  Diagnoses: {', '.join(note['diagnoses'])}")
            if 'vital_signs' in note and note['vital_signs']:
                vitals = ", ".join(f"{k}: {v}" for k, v in note['vital_signs'].items())
                summary_parts.append(f"  Vitals: {vitals}")
            if 'medications' in note and note['medications']:
                meds = ", ".join(note['medications'].keys())
                summary_parts.append(f"  New Medications: {meds}")

    @staticmethod
    def _add_audience_footer(summary_parts: List[str], audience: str) -> None:
        """Add audience-specific footer to the summary."""
        if audience == "family":
            summary_parts.extend([
                "\n---",
                "This summary is provided in plain language for family understanding."
            ])
        elif audience == "emergency":
            summary_parts.extend([
                "\n---",
                "CRITICAL: Review allergies and current medications before any intervention."
            ])

    def _generate_fallback_summary(self, context_data: Dict[str, Any], audience: str) -> str:
        """Generate a rule-based summary tailored to the audience."""
        patient = context_data["patient"]
        notes = context_data.get("notes", [])
        summary_parts = []

        # Build the summary in logical sections
        self._add_audience_intro(summary_parts, patient, audience)
        self._add_patient_allergies(summary_parts, patient)
        self._add_medications(summary_parts, patient)
        self._add_chronic_conditions(summary_parts, patient)
        self._add_recent_encounters(summary_parts, notes)
        self._add_audience_footer(summary_parts, audience)

        return "\n".join(part for part in summary_parts if part)


# Global AI service instance
ai_service = AIService()
