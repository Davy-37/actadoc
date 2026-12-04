"""Generator of synthetic energy performance certificates (DPE) for dwellings."""

from __future__ import annotations

import random
import re
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from faker import Faker

from actadoc.generation._base import DocumentGenerator, register_generator
from actadoc.generation._builder import DocumentBuilder
from actadoc.generation._energy_classes import energy_class
from actadoc.generation._formats import format_amount, format_date, format_surface
from actadoc.generation._schema import DocumentType, EntityType
from actadoc.generation._variation import HeadingStyle, TextVariation

# Range of issue dates, fixed so that the corpus does not depend on the run date.
_FIRST_ISSUE = date(2024, 1, 1)
_ISSUE_SPAN_DAYS = 900
_VALIDITY_YEARS = 10
# Rough cost of one kWh of primary energy, used only to make costs plausible.
_COST_PER_KWH = Decimal("0.12")


def _add_years(day: date, years: int) -> date:
    """Return the same day ``years`` later; 29 February becomes 28 February."""
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return day.replace(year=day.year + years, day=28)


def _round_to_ten(amount: Decimal) -> Decimal:
    """Round an amount to the nearest ten euros."""
    return (amount / 10).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * 10


# Labels of the stated energy class. ``STATED_CLASS`` reads the class back
# from any variant, for corpus statistics and tests.
CLASS_LABELS = ("Classe énergétique", "Étiquette énergie", "Classe DPE")
STATED_CLASS = re.compile(rf"(?:{'|'.join(CLASS_LABELS)}) : ([A-G])")

# Wording variants: each tuple holds equivalent phrasings, one is chosen per
# document by its TextVariation.
_TITLES = (
    "DIAGNOSTIC DE PERFORMANCE ÉNERGÉTIQUE (logement)",
    "DPE - DIAGNOSTIC DE PERFORMANCE ÉNERGÉTIQUE",
    "DIAGNOSTIC DE PERFORMANCE ÉNERGÉTIQUE",
    "RAPPORT DE DIAGNOSTIC DE PERFORMANCE ÉNERGÉTIQUE",
)
_NUMBER_LABELS = ("N° de diagnostic", "Numéro ADEME", "Référence du DPE")
_ENERGY_BLOCKS = (
    "Consommation d'énergie primaire : {energy} kWh/m²/an\n"
    "Émissions de gaz à effet de serre : {emissions} kg CO2/m²/an\n"
    f"{CLASS_LABELS[0]} : {{rating}}",
    "Ce logement consomme {energy} kWh/m²/an d'énergie primaire et émet "
    "{emissions} kg CO2/m²/an de gaz à effet de serre.\n"
    f"{CLASS_LABELS[1]} : {{rating}}",
    f"{CLASS_LABELS[2]} : {{rating}}\n"
    "Consommation (énergie primaire) : {energy} kWh/m²/an\n"
    "Émissions : {emissions} kg CO2/m²/an",
)
_COSTS = (
    (
        "Montant estimé des dépenses annuelles d'énergie pour un usage standard : entre ",
        " et ",
        ".",
    ),
    ("Estimation des coûts annuels : de ", " à ", " par an."),
    (
        "Coûts annuels d'énergie estimés entre ",
        " et ",
        " (prix moyens des énergies de l'année de référence).",
    ),
)
_VALIDITY = (
    ("Établi le ", ", valable jusqu'au ", "."),
    ("Date d'établissement : ", "\nDate de fin de validité : ", ""),
    ("Diagnostic réalisé le ", " ; il est valable dix ans, soit jusqu'au ", "."),
)
_HEATING = (
    "Chauffage : chaudière gaz à condensation\nEau chaude sanitaire : chaudière gaz",
    "Chauffage : radiateurs électriques\nEau chaude sanitaire : ballon électrique",
    "Chauffage : pompe à chaleur air/eau\nEau chaude sanitaire : ballon thermodynamique",
    "Chauffage : chaudière fioul\nEau chaude sanitaire : ballon électrique",
)
_WORKS = (
    "isolation des combles",
    "remplacement des fenêtres par du double vitrage",
    "isolation des murs par l'intérieur",
    "installation d'une ventilation mécanique",
    "remplacement de la chaudière",
)
_CONTEXTS = (
    "Diagnostic établi en vue de la vente du logement à {name}.",
    "Diagnostic établi en vue de la mise en location du logement à {name}.",
    "Diagnostic annexé au dossier de vente ; acquéreur pressenti : {name}.",
)

# Optional parts are included with these probabilities.
_P_DATES_FIRST = 0.4
_P_CONTEXT = 0.4
_P_HEATING = 0.5
_P_WORKS = 0.5


@register_generator(DocumentType.ENERGY_CERTIFICATE)
class EnergyCertificateGenerator(DocumentGenerator):
    """Generate energy performance certificates for a dwelling.

    Entities produced: owner and diagnostician (``party``), living area
    (``surface``), minimum and maximum estimated annual energy costs
    (``amount``), issue date and expiry date (``date``). Each appears exactly
    once.

    The energy class, primary energy consumption and emissions are written in
    the text but not labelled: they are not one of the six entity types. The
    class always matches the two values (see :func:`energy_class`). The
    certificate is valid for ten years.

    The wording varies between documents: title, number label, headings
    (numbered or not), layout of the identification, energy, cost and date
    blocks, dates at the top or at the end, and optional parts that are not
    annotated: context of the certificate (sale or rental, with the name of
    the buyer or tenant, who is not a party of the certificate), heating
    equipment and recommended works.

    Parameters
    ----------
    locale : str, default="fr_FR"
        Faker locale used for names, companies and addresses.
    """

    heading_styles = (HeadingStyle.ARABIC, HeadingStyle.PLAIN)

    def _compose(
        self, builder: DocumentBuilder, fake: Faker, rng: random.Random, text: TextVariation
    ) -> None:
        """Write an energy performance certificate into ``builder``."""
        # Values: drawn in a fixed order from ``fake`` and ``rng``.
        owner = fake.name()
        diagnostician = fake.name()
        while diagnostician == owner:
            diagnostician = fake.name()
        company = fake.company()
        address = fake.address().replace("\n", ", ")
        certificate_number = f"{rng.randrange(10**12):012d}"

        area = Decimal(rng.randrange(150, 1500)) / 10
        surface, surface_norm = format_surface(area)
        primary_energy = Decimal(rng.randrange(50, 551))
        emissions = (primary_energy * Decimal(rng.randrange(2, 26)) / 100).quantize(Decimal("1"))
        rating = energy_class(primary_energy, emissions)

        yearly_cost = primary_energy * area * _COST_PER_KWH
        cost_min, cost_min_norm = format_amount(_round_to_ten(yearly_cost * Decimal("0.8")))
        cost_max, cost_max_norm = format_amount(_round_to_ten(yearly_cost * Decimal("1.2")))

        issued_on = _FIRST_ISSUE + timedelta(days=rng.randrange(_ISSUE_SPAN_DAYS))
        issue, issue_norm = format_date(issued_on)
        expiry, expiry_norm = format_date(_add_years(issued_on, _VALIDITY_YEARS))

        # Wording and layout: drawn from ``text`` only (and ``fake`` after the values).
        def write_dates() -> None:
            before, between, after = text.pick(_VALIDITY)
            (
                builder.text(before)
                .entity(issue, EntityType.DATE, "issue_date", issue_norm)
                .text(between)
                .entity(expiry, EntityType.DATE, "expiry_date", expiry_norm)
                .text(after + "\n")
            )

        builder.text(f"{text.pick(_TITLES)}\n{text.pick(_NUMBER_LABELS)} : {certificate_number}\n")
        dates_first = text.maybe(_P_DATES_FIRST)
        if dates_first:
            write_dates()
        builder.text("\n")

        heading = text.heading(
            text.pick(("Informations générales", "Identification du logement", "Le logement"))
        )
        builder.text(f"{heading}\n")
        layout = text.pick(("owner_first", "surface_first", "diagnostician_first"))
        if layout == "owner_first":
            (
                builder.text(f"Adresse du bien : {address}\nPropriétaire : ")
                .entity(owner, EntityType.PARTY, "owner")
                .text("\nDiagnostiqueur : ")
                .entity(diagnostician, EntityType.PARTY, "diagnostician")
                .text(f", {company}\nSurface habitable : ")
                .entity(surface, EntityType.SURFACE, "living_area", surface_norm)
            )
        elif layout == "surface_first":
            (
                builder.text(f"Logement situé {address}, d'une surface habitable de ")
                .entity(surface, EntityType.SURFACE, "living_area", surface_norm)
                .text(".\nPropriétaire : ")
                .entity(owner, EntityType.PARTY, "owner")
                .text("\nDiagnostic réalisé par ")
                .entity(diagnostician, EntityType.PARTY, "diagnostician")
                .text(f" ({company}).")
            )
        else:
            (
                builder.text("Diagnostiqueur : ")
                .entity(diagnostician, EntityType.PARTY, "diagnostician")
                .text(f", {company}\nPropriétaire : ")
                .entity(owner, EntityType.PARTY, "owner")
                .text(f"\nAdresse : {address}\nSurface habitable : ")
                .entity(surface, EntityType.SURFACE, "living_area", surface_norm)
            )
        builder.text("\n")
        if text.maybe(_P_CONTEXT):
            builder.text(text.pick(_CONTEXTS).format(name=fake.name()) + "\n")
        builder.text("\n")

        if text.maybe(_P_HEATING):
            heading = text.heading(text.pick(("Équipements", "Installations de chauffage")))
            builder.text(f"{heading}\n{text.pick(_HEATING)}\n\n")

        heading = text.heading(
            text.pick(("Performance énergétique et climatique", "Étiquettes énergie et climat"))
        )
        block = text.pick(_ENERGY_BLOCKS).format(
            energy=primary_energy, emissions=emissions, rating=rating
        )
        builder.text(f"{heading}\n{block}\n\n")

        heading = text.heading(
            text.pick(("Estimation des coûts annuels d'énergie", "Coûts annuels d'énergie"))
        )
        before, between, after = text.pick(_COSTS)
        (
            builder.text(f"{heading}\n{before}")
            .entity(cost_min, EntityType.AMOUNT, "annual_cost_min", cost_min_norm)
            .text(between)
            .entity(cost_max, EntityType.AMOUNT, "annual_cost_max", cost_max_norm)
            .text(after + "\n")
        )

        if text.maybe(_P_WORKS):
            works = text.shuffled(_WORKS)[: text.rng.randrange(1, 4)]
            heading = text.heading(text.pick(("Recommandations de travaux", "Travaux conseillés")))
            builder.text(f"\n{heading}\n" + "\n".join(f"- {work}" for work in works) + "\n")

        if not dates_first:
            builder.text("\n")
            write_dates()
