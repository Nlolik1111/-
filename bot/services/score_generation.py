"""Сервис генерации нот и MIDI."""

from __future__ import annotations

import io
import os
import random
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional
from fractions import Fraction


from music21 import (
    chord as m21chord,
    clef,
    instrument,
    key,
    layout,
    meter,
    metadata,
    midi as m21midi,
    note as m21note,
    pitch as m21pitch,
    stream,
    tempo as m21tempo,
)
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

TICKS_PER_BEAT = 480

DIFFICULTY_LABELS = {
    "novice": "Новичок",
    "experienced": "Опытный",
    "advanced": "Продвинутый",
}

COMPOSER_LABELS = {
    "beethoven": "Уровень Бетховена",
    "mozart": "Уровень Моцарта",
    "chopin": "Уровень Шопена",
    "debussy": "Уровень Дебюсси",
}

_COMPOSER_TRAITS = {
    "beethoven": {"tempo_shift": 8, "mode_hint": "minor", "density_bonus": 1, "register_shift": -2, "texture": "octaves"},
    "mozart": {"tempo_shift": -4, "mode_hint": "major", "density_bonus": 0, "register_shift": 0, "texture": "alberti"},
    "chopin": {"tempo_shift": 0, "mode_hint": "minor", "density_bonus": 1, "register_shift": -1, "texture": "arpeggio"},
    "debussy": {"tempo_shift": -6, "mode_hint": "modal", "density_bonus": -1, "register_shift": 1, "texture": "planing"},
}

Scale = list[int]


@dataclass(slots=True)
class ScoreGenerationRequest:
    prompt: str
    title: str
    authors: list[str]
    styles: list[str]
    preferred_tempo: str
    intensity: str
    length: str
    mood: str
    disliked_styles: list[str]
    favorite_styles: list[str]
    difficulty: str
    composer_profile: str
    is_premium: bool


@dataclass(slots=True)
class ScoreGenerationResult:
    midi_bytes: bytes
    musicxml_bytes: bytes
    pdf_bytes: bytes
    tempo_bpm: int
    key_signature: str
    structure_summary: str
    difficulty_label: str
    composer_label: str


@dataclass(slots=True)
class NoteEvent:
    pitches: list[int]
    start: int
    duration: int
    velocity: int
    measure: int
    offset_beats: float


class ScoreGenerationService:
    """Создаёт MIDI, MusicXML и PDF на основе пользовательского запроса.
    Не знает ничего про aiogram — только генерит байты и (опц.) сохраняет их на диск.
    """

    def __init__(self, storage_dir: Path) -> None:
        self.storage_dir = storage_dir

    async def generate(self, request: ScoreGenerationRequest) -> ScoreGenerationResult:
        # Аналитика промпта и построение материала
        analysis = _analyze_prompt(request)
        melody = _compose_melody(analysis)
        accompaniment = _compose_left_hand(melody, analysis)

        # Сборка партитуры
        score = _build_score_stream(melody, accompaniment, analysis)

        # Экспорт во все форматы
        midi_bytes = _score_to_midi_bytes(score)
        musicxml_bytes = _score_to_musicxml_bytes(score)
        pdf_bytes = _score_to_pdf_bytes(analysis, melody, accompaniment)

        # Возврат результата (отправка пользователю — задача хендлера)
        return ScoreGenerationResult(
            midi_bytes=midi_bytes,
            musicxml_bytes=musicxml_bytes,
            pdf_bytes=pdf_bytes,
            tempo_bpm=analysis["tempo_bpm"],
            key_signature=analysis["key_signature"],
            structure_summary=analysis["structure_summary"],
            difficulty_label=analysis["difficulty_label"],
            composer_label=analysis["composer_label"],
        )

    def persist_result(
        self,
        user_id: int,
        result: ScoreGenerationResult,
        *,
        identifier: uuid.UUID | None = None,
    ) -> tuple[str, str, str]:
        """Сохраняет файлы на диск и возвращает пути.

        Возвращает:
            (midi_path, musicxml_path, pdf_path)
        """
        identifier = identifier or uuid.uuid4()
        base_dir = self.storage_dir / f"user_{user_id}"
        base_dir.mkdir(parents=True, exist_ok=True)

        midi_path = base_dir / f"{identifier}.mid"
        musicxml_path = base_dir / f"{identifier}.musicxml"
        pdf_path = base_dir / f"{identifier}.pdf"

        midi_path.write_bytes(result.midi_bytes)
        musicxml_path.write_bytes(result.musicxml_bytes)
        pdf_path.write_bytes(result.pdf_bytes)

        return str(midi_path), str(musicxml_path), str(pdf_path)



def _analyze_prompt(request: ScoreGenerationRequest) -> dict:
    random.seed(hash(request.prompt) % (2**32))
    keywords = " ".join(request.styles + [request.prompt]).lower()
    composer_traits = _composer_traits(request.composer_profile)
    tempo = _resolve_tempo(request, keywords, composer_traits)
    mode = _resolve_mode(keywords, request.disliked_styles, composer_traits)
    register = _resolve_register(keywords, composer_traits)
    density = _resolve_density(request.intensity, keywords, request.difficulty, composer_traits)
    measures = _resolve_length(request.length)
    structure = _build_structure(measures, request.mood, keywords, composer_traits)
    scale = _build_scale(mode)
    return {
        "tempo_bpm": tempo,
        "mode": mode,
        "register": register,
        "density": density,
        "measures": measures,
        "scale": scale,
        "structure": structure,
        "key_signature": _mode_to_signature(mode),
        "structure_summary": _structure_to_text(structure),
        "title": request.title,
        "authors": request.authors,
        "difficulty": request.difficulty,
        "difficulty_label": DIFFICULTY_LABELS.get(request.difficulty, request.difficulty.title()),
        "composer_profile": request.composer_profile,
        "composer_label": COMPOSER_LABELS.get(request.composer_profile, request.composer_profile.title()),
        "composer_traits": composer_traits,
    }


def _composer_traits(profile: str) -> dict:
    traits = _COMPOSER_TRAITS.get(profile, {})
    return {
        "tempo_shift": traits.get("tempo_shift", 0),
        "mode_hint": traits.get("mode_hint"),
        "density_bonus": traits.get("density_bonus", 0),
        "register_shift": traits.get("register_shift", 0),
        "texture": traits.get("texture", "octaves"),
    }


def _resolve_tempo(request: ScoreGenerationRequest, keywords: str, composer_traits: dict) -> int:
    tempo_map = {
        "adagio": 60,
        "andante": 76,
        "moderato": 96,
        "allegro": 120,
        "presto": 150,
    }
    for key_word, value in tempo_map.items():
        if key_word in keywords:
            return value
    preference_map = {
        "adagio": 66,
        "andante": 76,
        "moderato": 96,
        "allegro": 120,
        "presto": 144,
    }
    base = preference_map.get(request.preferred_tempo, 100 if request.is_premium else 92)
    base += composer_traits.get("tempo_shift", 0)
    if "спокой" in keywords:
        base -= 6
    if "бур" in keywords or "эпич" in keywords:
        base += 6
    return max(54, min(base, 176))


def _resolve_mode(keywords: str, disliked_styles: Iterable[str], composer_traits: dict) -> str:
    mode_hint = composer_traits.get("mode_hint")
    if mode_hint == "minor":
        default_mode = "d-minor"
    elif mode_hint == "major":
        default_mode = "c-major"
    elif mode_hint == "modal":
        default_mode = random.choice(["d-minor", "g-major"])
    else:
        default_mode = "c-major"
    major_keywords = ["светл", "радост", "торжествен", "мажор", "brigh", "epic"]
    minor_keywords = ["минор", "dram", "мрак", "тос", "melanch", "dark"]
    for word in major_keywords:
        if word in keywords:
            return "c-major"
    for word in minor_keywords:
        if word in keywords:
            return "a-minor"
    if any("jazz" in style for style in disliked_styles):
        return "c-major"
    return default_mode


def _resolve_register(keywords: str, composer_traits: dict) -> int:
    register = 0
    if "низк" in keywords:
        register = -12
    elif "высок" in keywords or "легк" in keywords:
        register = 5
    register += composer_traits.get("register_shift", 0) * 2
    return max(-18, min(register, 12))


def _resolve_density(intensity: str, keywords: str, difficulty: str, composer_traits: dict) -> int:
    base = {
        "мягкая": 2,
        "сбалансированная": 3,
        "выразительная": 4,
        "энергичная": 5,
    }.get(intensity.lower(), 3)
    if difficulty == "novice":
        base = max(2, base - 1)
    elif difficulty == "advanced":
        base += 1
    base += composer_traits.get("density_bonus", 0)
    if "бур" in keywords or "epic" in keywords:
        base += 1
    if "спокой" in keywords or "легк" in keywords:
        base -= 1
    return max(1, min(base, 6))


def _resolve_length(length: str) -> int:
    if "корот" in length:
        return 12
    if "протяж" in length or "длин" in length:
        return 32
    return 20


def _build_structure(measures: int, mood: str, keywords: str, composer_traits: dict) -> list[str]:
    sections = []
    remaining = measures
    moods = ["вступление", "развитие", "кульминация", "кода"]
    texture = composer_traits.get("texture")
    while remaining > 0:
        length = min(random.randint(4, 8), remaining)
        remaining -= length
        section = random.choice(moods)
        if "эпич" in keywords or texture == "octaves":
            section = "кульминация"
        elif "спокой" in keywords and texture != "octaves":
            section = "вступление"
        elif "драм" in keywords:
            section = "развитие"
        sections.append(f"{section} ({length} тактов)")
    if mood.lower().startswith("спокой") and sections:
        sections[-1] = "затухание (4 такта)"
    if texture == "planing":
        sections = [s.replace("развитие", "импрессионизм") for s in sections]
    return sections


def _build_scale(mode: str) -> Scale:
    base_notes = {
        "c-major": [0, 2, 4, 5, 7, 9, 11],
        "g-major": [7, 9, 11, 0, 2, 4, 6],
        "a-minor": [9, 11, 0, 2, 4, 5, 7],
        "d-minor": [2, 4, 5, 7, 9, 10, 0],
    }
    return base_notes.get(mode, base_notes["c-major"])


def _mode_to_signature(mode: str) -> str:
    return {
        "c-major": "0",
        "g-major": "1#",
        "a-minor": "0",
        "d-minor": "1b",
    }.get(mode, "0")


def _compose_melody(analysis: dict) -> list[NoteEvent]:
    random.seed(hash(analysis["title"]) ^ hash(analysis["tempo_bpm"]))
    scale = analysis["scale"]
    register_shift = analysis["register"]
    density = analysis["density"]
    measures = analysis["measures"]
    difficulty = analysis["difficulty"]
    texture = analysis["composer_traits"].get("texture", "octaves")
    melody: list[NoteEvent] = []
    extra_notes = 1 if difficulty == "advanced" else 0
    note_count = density + extra_notes
    for measure in range(measures):
        measure_start = measure * 4 * TICKS_PER_BEAT
        motif_source = random.sample(scale, min(len(scale), note_count + 2))
        if difficulty == "novice":
            motif_source = sorted(motif_source)
        motif = motif_source[:note_count]
        durations = _choose_durations(len(motif), difficulty, texture)
        current_tick = measure_start
        for step, duration in zip(motif, durations):
            midi_note = _clamp_midi(60 + step + register_shift)
            velocity = int(72 + random.randint(-8, 12) + (5 if difficulty == "advanced" else 0))
            melody.append(
                NoteEvent(
                    pitches=[midi_note],
                    start=current_tick,
                    duration=int(TICKS_PER_BEAT * duration),
                    velocity=max(30, min(velocity, 112)),
                    measure=measure,
                    offset_beats=(current_tick - measure_start) / TICKS_PER_BEAT,
                )
            )
            current_tick += int(TICKS_PER_BEAT * duration)
    return melody


def _choose_durations(count: int, difficulty: str, texture: str) -> list[float]:
    # Разрешённые длительности в четвертях: 1.5, 1.0, 0.75, 0.5, 0.25
    # (всё на сетке 1/4, никаких масштабирований)
    if difficulty == "novice":
        base = [1.0, 0.5, 0.5, 0.25, 0.25]
    elif difficulty == "experienced":
        base = [1.0, 0.5, 0.75, 0.5, 0.25]
    else:
        base = [0.5, 0.5, 0.75, 1.0, 0.25, 1.5]

    if texture == "arpeggio":
        base.extend([0.5, 0.5])

    random.shuffle(base)

    durations: list[float] = []
    remaining = Fraction(4, 1)  # ровно 4 четверти

    i = 0
    while len(durations) < count and remaining > Fraction(0, 1):
        d = Fraction.from_float(base[i % len(base)]).limit_denominator(4)  # снапим к 1/4
        d = min(d, remaining)  # не выходим за границу такта
        # отбрасываем слишком мелкое
        if d < Fraction(1, 4):  # меньше шестнадцатой не берём
            break
        durations.append(float(d))
        remaining -= d
        i += 1

    # Если остался след < 1/4 — игнорируем, не пытаемся его набить крошками.
    return durations


def _compose_left_hand(melody: list[NoteEvent], analysis: dict) -> list[NoteEvent]:
    measures = analysis["measures"]
    composer = analysis["composer_profile"]
    difficulty = analysis["difficulty"]
    scale = analysis["scale"]
    traits = analysis["composer_traits"]
    register_adjust = traits.get("register_shift", 0) * 2
    grouped_melody = _group_events_by_measure(melody, measures)
    accompaniment: list[NoteEvent] = []
    for measure in range(measures):
        measure_start = measure * 4 * TICKS_PER_BEAT
        root = _infer_measure_root(grouped_melody[measure], scale, measure, register_adjust)
        pattern = _left_hand_pattern(root, difficulty, composer, measure)
        for offset, length, pitches in pattern:
            start_tick = measure_start + int(offset * TICKS_PER_BEAT)
            duration_ticks = int(length * TICKS_PER_BEAT)
            accompaniment.append(
                NoteEvent(
                    pitches=[_clamp_midi(p) for p in pitches],
                    start=start_tick,
                    duration=duration_ticks,
                    velocity=60 + (6 if difficulty != "novice" else 0),
                    measure=measure,
                    offset_beats=offset,
                )
            )
    return accompaniment


def _infer_measure_root(notes: list[NoteEvent], scale: Scale, measure_index: int, register_adjust: int) -> int:
    if notes:
        candidate = min(event.pitches[0] for event in notes)
        return max(30, candidate - 24)
    base_pc = scale[(measure_index * 2) % len(scale)]
    return max(30, 36 + base_pc + register_adjust)


def _left_hand_pattern(root: int, difficulty: str, composer: str, measure_index: int) -> list[tuple[float, float, list[int]]]:
    fifth = root + 7
    third = root + 4
    octave = root + 12
    low_octave = root - 12
    ninth = root + 14
    fourth = root + 5
    seventh = root + 10          # ← вот этого не хватало
    eleventh = root + 17
    thirteenth = root + 21
    if composer == "beethoven":
        if difficulty == "novice":
            return [(0.0, 4.0, [root, low_octave])]
        if difficulty == "experienced":
            return [(0.0, 2.0, [root, low_octave]), (2.0, 2.0, [fifth, root])]
        return [
            (0.0, 1.0, [root, low_octave]),
            (1.0, 1.0, [fifth, root]),
            (2.0, 1.0, [octave, root]),
            (3.0, 1.0, [fifth, low_octave]),
        ]
    if composer == "mozart":
        if difficulty == "novice":
            return [(0.0, 2.0, [root]), (2.0, 2.0, [fifth])]
        if difficulty == "experienced":
            return [
                (0.0, 1.0, [root]),
                (1.0, 1.0, [octave]),
                (2.0, 1.0, [third]),
                (3.0, 1.0, [octave]),
            ]
        return [
            (0.0, 0.5, [root]),
            (0.5, 0.5, [octave]),
            (1.0, 0.5, [third]),
            (1.5, 0.5, [octave]),
            (2.0, 0.5, [fifth]),
            (2.5, 0.5, [octave]),
            (3.0, 0.5, [third]),
            (3.5, 0.5, [octave]),
        ]
    if composer == "chopin":
        if difficulty == "novice":
            return [(0.0, 2.0, [root]), (2.0, 2.0, [octave])]
        if difficulty == "experienced":
            return [
                (0.0, 0.5, [root]),
                (0.5, 0.5, [third]),
                (1.0, 0.5, [fifth]),
                (1.5, 0.5, [octave]),
                (2.0, 0.5, [third]),
                (2.5, 0.5, [fifth]),
                (3.0, 0.5, [octave]),
                (3.5, 0.5, [third]),
            ]
        return [
            (0.0, 0.5, [low_octave]),
            (0.5, 0.5, [root]),
            (1.0, 0.5, [third]),
            (1.5, 0.5, [fifth]),
            (2.0, 0.5, [octave]),
            (2.5, 0.5, [third]),
            (3.0, 0.5, [ninth]),
            (3.5, 0.5, [octave]),
        ]
    planing_offset = (measure_index % 3) * 2
    root += planing_offset
    if difficulty == "novice":
        return [(0.0, 4.0, [root, fourth, ninth])]
    if difficulty == "experienced":
        return [
            (0.0, 2.0, [root, fourth, ninth]),
            (2.0, 2.0, [third, seventh, eleventh]),
        ]
    return [
        (0.0, 1.0, [root, fourth, ninth]),
        (1.0, 1.0, [third, seventh, eleventh]),
        (2.0, 1.0, [fifth, ninth, thirteenth]),
        (3.0, 1.0, [third, seventh, eleventh]),
    ]


def _clamp_midi(value: int) -> int:
    return max(21, min(value, 96))


def _group_events_by_measure(events: list[NoteEvent], total_measures: int) -> list[list[NoteEvent]]:
    grouped: dict[int, list[NoteEvent]] = {i: [] for i in range(total_measures)}
    for event in events:
        grouped.setdefault(event.measure, []).append(event)
    for measure_events in grouped.values():
        measure_events.sort(key=lambda item: item.offset_beats)
    return [grouped[i] for i in range(total_measures)]


def _structure_to_text(structure: Iterable[str]) -> str:
    return ", ".join(structure)


def _build_score_stream(melody: list[NoteEvent], accompaniment: list[NoteEvent], analysis: dict) -> stream.Score:
    score = stream.Score(id="PianoScore")
    score.metadata = metadata.Metadata()
    score.metadata.title = analysis["title"]
    if analysis["authors"]:
        score.metadata.composer = ", ".join(analysis["authors"])

    right_part = stream.Part(id="PianoRH")
    right_part.partName = "Piano RH"
    right_part.insert(0, instrument.Piano())
    right_part.insert(0, clef.TrebleClef())
    right_part.insert(0, m21tempo.MetronomeMark(number=analysis["tempo_bpm"]))
    right_part.insert(0, meter.TimeSignature("4/4"))
    right_part.insert(0, key.KeySignature(_signature_to_fifths_value(analysis["key_signature"])))

    left_part = stream.Part(id="PianoLH")
    left_part.partName = "Piano LH"
    left_part.insert(0, instrument.Piano())
    left_part.insert(0, clef.BassClef())
    left_part.insert(0, meter.TimeSignature("4/4"))
    left_part.insert(0, key.KeySignature(_signature_to_fifths_value(analysis["key_signature"])))

    grouped_right = _group_events_by_measure(melody, analysis["measures"])
    grouped_left = _group_events_by_measure(accompaniment, analysis["measures"])

    for measure_number in range(analysis["measures"]):
        treble_measure = stream.Measure(number=measure_number + 1)
        for event in grouped_right[measure_number]:
            treble_measure.append(_event_to_element(event))
        right_part.append(treble_measure)

        bass_measure = stream.Measure(number=measure_number + 1)
        for event in grouped_left[measure_number]:
            bass_measure.append(_event_to_element(event))
        left_part.append(bass_measure)

    staff_group = layout.StaffGroup([right_part, left_part], name="Piano", abbreviation="Pno.", symbol="brace", barTogether=True)
    score.insert(0, staff_group)
    score.insert(0, right_part)
    score.insert(0, left_part)
    return score


def _event_to_element(event: NoteEvent):
    if len(event.pitches) == 1:
        element = m21note.Note()
        element.pitch.midi = event.pitches[0]
    else:
        element = m21chord.Chord(event.pitches)

    # --- вот это место исправляем ---
    ql = event.duration / TICKS_PER_BEAT
    ql = max(0.25, round(ql * 4) / 4)  # снапим длительность к сетке 1/4
    element.quarterLength = ql
    # ---------------------------------

    if hasattr(element, "volume"):
        element.volume.velocity = event.velocity

    # желательно добавить снап оффсета, чтобы ноты стояли точно на сетке
    element.offset = round(event.offset_beats * 4) / 4

    return element



def _score_to_midi_bytes(score: stream.Score) -> bytes:
    from music21 import midi as m21midi

    # аккуратно нормализуем длительности и связи
    score.makeNotation(inPlace=True, cautionaryNotImmediateRepeat=False)

    with tempfile.NamedTemporaryFile(suffix=".musicxml", delete=False) as tmp:
        temp_path = Path(tmp.name)
    try:
        score.write("musicxml", fp=str(temp_path))
        data = temp_path.read_bytes()
    finally:
        try:
            os.remove(temp_path)
        except FileNotFoundError:
            pass
    return data


def _score_to_musicxml_bytes(score: stream.Score) -> bytes:
    with tempfile.NamedTemporaryFile(suffix=".musicxml", delete=False) as tmp:
        temp_path = Path(tmp.name)
    try:
        score.write("musicxml", fp=str(temp_path))
        data = temp_path.read_bytes()
    finally:
        try:
            os.remove(temp_path)
        except FileNotFoundError:
            pass
    return data


def _score_to_pdf_bytes(analysis: dict, melody: list[NoteEvent], accompaniment: list[NoteEvent]) -> bytes:
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    left_margin = 50
    right_margin = 50
    top_margin = 120
    bottom_margin = 70
    staff_line_spacing = 10
    staff_gap = 42
    system_spacing = 150
    measures_per_system = 3 if analysis["difficulty"] == "novice" else 4
    staff_width = width - left_margin - right_margin
    grouped_right = _group_events_by_measure(melody, analysis["measures"])
    grouped_left = _group_events_by_measure(accompaniment, analysis["measures"])
    total_measures = analysis["measures"]
    authors_line = ", ".join(analysis["authors"]) if analysis["authors"] else "Не указан"

    def draw_header() -> None:
        pdf.setFont("Helvetica-Bold", 16)
        pdf.drawCentredString(width / 2, height - 40, analysis["title"])
        pdf.setFont("Helvetica", 10)
        pdf.drawCentredString(width / 2, height - 58, f"Композитор: {authors_line}")
        pdf.drawCentredString(
            width / 2,
            height - 72,
            f"Стиль: {analysis['composer_label']} • Сложность: {analysis['difficulty_label']}",
        )
        pdf.drawCentredString(
            width / 2,
            height - 86,
            f"Темп: {analysis['tempo_bpm']} BPM • Лад: {analysis['key_signature']}",
        )

    draw_header()
    system_top = height - top_margin
    current_measure = 0
    while current_measure < total_measures:
        if system_top - (2 * 4 * staff_line_spacing + staff_gap) < bottom_margin:
            pdf.showPage()
            draw_header()
            system_top = height - top_margin
        treble_top = system_top
        bass_top = treble_top - (4 * staff_line_spacing + staff_gap)
        treble_center = treble_top - 2 * staff_line_spacing
        bass_center = bass_top - 2 * staff_line_spacing

        for i in range(5):
            y = treble_top - i * staff_line_spacing
            pdf.line(left_margin, y, left_margin + staff_width, y)
        for i in range(5):
            y = bass_top - i * staff_line_spacing
            pdf.line(left_margin, y, left_margin + staff_width, y)
        pdf.setLineWidth(1)
        pdf.line(left_margin - 6, treble_top, left_margin - 6, bass_top - 4 * staff_line_spacing)
        pdf.line(left_margin - 6, treble_top, left_margin - 2, treble_top)
        pdf.line(left_margin - 6, bass_top - 4 * staff_line_spacing, left_margin - 2, bass_top - 4 * staff_line_spacing)
        pdf.setFont("Helvetica", 18)
        pdf.drawString(left_margin - 24, treble_top - 1.5 * staff_line_spacing, "𝄞")
        pdf.drawString(left_margin - 24, bass_top - 1.5 * staff_line_spacing, "𝄢")

        measures_this_system = min(measures_per_system, total_measures - current_measure)
        measure_width = staff_width / measures_per_system
        for j in range(measures_this_system + 1):
            x = left_margin + j * measure_width
            pdf.line(x, treble_top, x, bass_top - 4 * staff_line_spacing)

        for index in range(measures_this_system):
            measure_number = current_measure + index
            measure_x_start = left_margin + index * measure_width
            inner_width = measure_width - 24
            if inner_width <= 0:
                inner_width = measure_width
            for event in grouped_right[measure_number]:
                x = measure_x_start + 12 + (event.offset_beats / 4) * inner_width
                _draw_pdf_note(pdf, x, event, treble_top, treble_center, staff_line_spacing, clef_type="treble")
            for event in grouped_left[measure_number]:
                x = measure_x_start + 12 + (event.offset_beats / 4) * inner_width
                _draw_pdf_note(pdf, x, event, bass_top, bass_center, staff_line_spacing, clef_type="bass")

        current_measure += measures_this_system
        system_top -= system_spacing

    pdf.setFont("Helvetica-Oblique", 9)
    pdf.drawString(left_margin, bottom_margin - 20, f"Структура: {analysis['structure_summary']}")
    pdf.save()
    buffer.seek(0)
    return buffer.read()


def _draw_pdf_note(
    pdf: canvas.Canvas,
    x: float,
    event: NoteEvent,
    staff_top: float,
    staff_center: float,
    line_spacing: float,
    *,
    clef_type: str,
) -> None:
    note_width = 5
    note_height = 3.5
    reference = m21pitch.Pitch("B4") if clef_type == "treble" else m21pitch.Pitch("D3")
    top_line = staff_top
    bottom_line = staff_top - 4 * line_spacing
    positions: list[float] = []
    for midi_value in sorted(event.pitches):
        pitch_obj = m21pitch.Pitch(midi_value)
        steps = pitch_obj.diatonicNoteNum - reference.diatonicNoteNum
        y = staff_center + steps * (line_spacing / 2)
        positions.append(y)
        filled = 1 if event.duration <= TICKS_PER_BEAT * 1.5 else 0
        pdf.ellipse(x - note_width, y - note_height, x + note_width, y + note_height, stroke=1, fill=filled)
        _draw_ledger_lines(pdf, x, y, top_line, bottom_line, line_spacing)
    if not positions:
        return
    if clef_type == "treble":
        stem_start = min(positions)
        stem_end = stem_start + 26
        pdf.line(x + note_width, stem_start, x + note_width, stem_end)
    else:
        stem_start = max(positions)
        stem_end = stem_start - 26
        pdf.line(x - note_width, stem_start, x - note_width, stem_end)


def _draw_ledger_lines(
    pdf: canvas.Canvas,
    x: float,
    y: float,
    top_line: float,
    bottom_line: float,
    line_spacing: float,
) -> None:
    ledger_length = 12
    if y > top_line:
        current = top_line + line_spacing / 2
        while current <= y + 1:
            pdf.line(x - ledger_length, current, x + ledger_length, current)
            current += line_spacing / 2
    elif y < bottom_line:
        current = bottom_line - line_spacing / 2
        while current >= y - 1:
            pdf.line(x - ledger_length, current, x + ledger_length, current)
            current -= line_spacing / 2


def _signature_to_fifths_value(signature: str) -> int:
    if signature == "0":
        return 0
    if signature.endswith("#"):
        return int(signature[:-1])
    if signature.endswith("b"):
        return -int(signature[:-1])
    return 0


__all__ = [
    "ScoreGenerationService",
    "ScoreGenerationRequest",
    "ScoreGenerationResult",
    "DIFFICULTY_LABELS",
    "COMPOSER_LABELS",
]
