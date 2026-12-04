"""Generator of synthetic residential leases (unfurnished main residence)."""

from __future__ import annotations

import random
import re
from datetime import date, timedelta
from decimal import Decimal

from faker import Faker

from actadoc.generation._base import DocumentGenerator, register_generator
from actadoc.generation._builder import DocumentBuilder
from actadoc.generation._energy_classes import energy_class
from actadoc.generation._formats import format_amount, format_date, format_surface
from actadoc.generation._schema import DocumentType, EntityType
from actadoc.generation._variation import TextVariation

# Range of signature dates, fixed so that the corpus does not depend on the run date.
_FIRST_SIGNATURE = date(2024, 1, 1)
_SIGNATURE_SPAN_DAYS = 900

_TERMINATION_CLAUSES = (
    "Le présent contrat sera résilié de plein droit à défaut de paiement du loyer "
    "ou des charges aux termes convenus, six semaines après un commandement de payer "
    "demeuré infructueux.",
    "À défaut de paiement du loyer et des charges ou de versement du dépôt de garantie, "
    "le bail sera résilié de plein droit six semaines après un commandement de payer "
    "resté sans effet.",
)


# Wording variants. Each tuple holds equivalent phrasings; a document uses one
# of them, chosen by its TextVariation. Templates with two entities are split
# into (before, between, after) pieces.
_TITLES = (
    "CONTRAT DE LOCATION",
    "BAIL D'HABITATION",
    "CONTRAT DE BAIL",
    "BAIL À USAGE D'HABITATION",
)
_SUBTITLES = (
    "Logement nu à usage de résidence principale",
    "Location d'un logement vide à usage de résidence principale",
    "Local à usage d'habitation non meublé",
)
_LAW_MENTIONS = (
    "(soumis à la loi n° 89-462 du 6 juillet 1989)",
    "Régi par la loi n° 89-462 du 6 juillet 1989 tendant à améliorer les rapports locatifs",
    "(titre Ier de la loi du 6 juillet 1989)",
)
_PARTIES = (
    (
        "Le présent contrat est conclu entre les soussignés :\n- ",
        ", ci-après dénommé(e) « le bailleur » ;\n- ",
        ", ci-après dénommé(e) « le locataire ».",
    ),
    ("Bailleur : ", "\nLocataire : ", ""),
    (
        "",
        ", propriétaire, désigné(e) ci-après « le bailleur », d'une part,\net ",
        ", désigné(e) ci-après « le locataire », d'autre part.",
    ),
)
_PREMISES = (
    (
        "Le présent contrat a pour objet la location d'un logement situé {address}, "
        "d'une surface habitable de ",
        ".",
    ),
    ("Le logement loué est situé {address}. Surface habitable : ", "."),
    ("Adresse du logement : {address}\nSurface habitable : ", ""),
)
_TERM = (
    ("Le contrat prend effet le ", " pour une durée de trois ans."),
    ("Date de prise d'effet : ", "\nDurée : 3 ans"),
    ("Le bail est consenti pour une durée de trois années à compter du ", "."),
)
_RENT = (
    (
        "Le montant du loyer mensuel est fixé à ",
        ", auquel s'ajoute une provision sur charges de ",
        ".",
    ),
    ("Loyer mensuel hors charges : ", "\nProvision mensuelle sur charges : ", ""),
    (
        "Le loyer est fixé à ",
        " par mois, charges en sus. Les charges récupérables donnent lieu au "
        "versement de provisions mensuelles de ",
        ".",
    ),
)
_DEPOSIT = (
    ("Le locataire verse un dépôt de garantie de ", "."),
    ("Dépôt de garantie : ", ", soit un mois de loyer hors charges."),
    (
        "À la signature du présent contrat, le locataire remet au bailleur la somme de ",
        " à titre de dépôt de garantie.",
    ),
)
_INVENTORY = (
    "Un état des lieux est établi contradictoirement par les parties lors de la "
    "remise et de la restitution des clés.",
    "L'état des lieux d'entrée est annexé au présent contrat.",
)
_CLOSINGS = (
    ("Fait le ", ", en deux exemplaires originaux."),
    ("Signé le ", "."),
    ("Fait à {city}, le ", ", en deux exemplaires."),
)

# Optional parts are included with these probabilities.
_P_PAYMENT_DAY = 0.5
_P_DEPOSIT_WITHOUT_HEADING = 0.3
_P_INVENTORY = 0.5
_P_DIAGNOSTICS = 0.4
_P_SIGNATURE_BLOCK = 0.6

_CITY = re.compile(r"\b\d{5} (.+)$")


@register_generator(DocumentType.LEASE)
class LeaseGenerator(DocumentGenerator):
    """Generate residential leases modelled on the standard unfurnished lease.

    Entities produced: landlord and tenant (``party``), living area
    (``surface``), start date (``date``), rent, service charges and security
    deposit (``amount``), termination clause (``termination_clause``) and
    signature date (``date``). Each appears exactly once.

    The wording varies between documents: title, heading numbering,
    phrasings, whether the security deposit has its own section, the order of
    the term and financial sections, and optional sections (inventory of
    fixtures, technical diagnostics with an energy class that is not
    annotated). The landlord always comes before the tenant and the signature
    date ends the document.

    The security deposit equals one month of rent excluding charges, the legal
    maximum for an unfurnished lease. The start date follows the signature date.

    Parameters
    ----------
    locale : str, default="fr_FR"
        Faker locale used for names and addresses.
    """

    def _compose(
        self, builder: DocumentBuilder, fake: Faker, rng: random.Random, text: TextVariation
    ) -> None:
        """Write a lease into ``builder``."""
        # Values: drawn in a fixed order from ``fake`` and ``rng``.
        landlord = fake.name()
        tenant = fake.name()
        while tenant == landlord:
            tenant = fake.name()
        address = fake.address().replace("\n", ", ")

        surface, surface_norm = format_surface(Decimal(rng.randrange(180, 1400)) / 10)
        rent_value = Decimal(rng.randrange(450, 2500))
        rent, rent_norm = format_amount(rent_value)
        charges, charges_norm = format_amount(Decimal(rng.randrange(30, 250)))
        deposit, deposit_norm = format_amount(rent_value)

        signed_on = _FIRST_SIGNATURE + timedelta(days=rng.randrange(_SIGNATURE_SPAN_DAYS))
        starts_on = signed_on + timedelta(days=rng.randrange(1, 45))
        signature, signature_norm = format_date(signed_on)
        start, start_norm = format_date(starts_on)
        clause = rng.choice(_TERMINATION_CLAUSES)

        # Wording and layout: drawn from ``text`` only.
        builder.text(
            f"{text.pick(_TITLES)}\n{text.pick(_SUBTITLES)}\n{text.pick(_LAW_MENTIONS)}\n\n"
            f"{text.heading(text.pick(('Désignation des parties', 'Les parties')))}\n"
        )
        before, between, after = text.pick(_PARTIES)
        (
            builder.text(before)
            .entity(landlord, EntityType.PARTY, "landlord")
            .text(between)
            .entity(tenant, EntityType.PARTY, "tenant")
            .text(after + "\n\n")
        )

        heading = text.heading(
            text.pick(("Objet du contrat", "Désignation du logement", "Consistance du logement"))
        )
        before, after = text.pick(_PREMISES)
        (
            builder.text(f"{heading}\n{before.format(address=address)}")
            .entity(surface, EntityType.SURFACE, "living_area", surface_norm)
            .text(after + "\n\n")
        )

        for section in text.shuffled(("term", "money")):
            if section == "term":
                heading = text.heading(
                    text.pick(("Date de prise d'effet et durée", "Durée du contrat"))
                )
                before, after = text.pick(_TERM)
                (
                    builder.text(f"{heading}\n{before}")
                    .entity(start, EntityType.DATE, "start_date", start_norm)
                    .text(after + "\n\n")
                )
                continue
            heading = text.heading(
                text.pick(("Conditions financières", "Loyer et charges", "Montant du loyer"))
            )
            before, between, after = text.pick(_RENT)
            (
                builder.text(f"{heading}\n{before}")
                .entity(rent, EntityType.AMOUNT, "rent", rent_norm)
                .text(between)
                .entity(charges, EntityType.AMOUNT, "service_charges", charges_norm)
                .text(after)
            )
            if text.maybe(_P_PAYMENT_DAY):
                day = text.pick(("1er", "5", "10"))
                builder.text(f" Le loyer est payable d'avance, le {day} de chaque mois.")
            if text.maybe(_P_DEPOSIT_WITHOUT_HEADING):
                builder.text("\n")
            else:
                heading = text.heading(text.pick(("Garanties", "Dépôt de garantie")))
                builder.text(f"\n\n{heading}\n")
            before, after = text.pick(_DEPOSIT)
            (
                builder.text(before)
                .entity(deposit, EntityType.AMOUNT, "security_deposit", deposit_norm)
                .text(after + "\n\n")
            )

        if text.maybe(_P_INVENTORY):
            builder.text(f"{text.heading('État des lieux')}\n{text.pick(_INVENTORY)}\n\n")
        if text.maybe(_P_DIAGNOSTICS):
            consumption = Decimal(text.rng.randrange(50, 450))
            emissions = Decimal(text.rng.randrange(3, 90))
            heading = text.heading(
                text.pick(("Diagnostics annexés", "Dossier de diagnostic technique"))
            )
            builder.text(
                f"{heading}\nLe dossier de diagnostic technique annexé comprend le "
                f"diagnostic de performance énergétique : classe "
                f"{energy_class(consumption, emissions)} ({consumption} kWh/m²/an).\n\n"
            )

        heading = text.heading(text.pick(("Clause résolutoire", "Résiliation de plein droit")))
        builder.text(f"{heading}\n").entity(clause, EntityType.TERMINATION_CLAUSE, "termination")

        city = _CITY.search(address)
        closings = _CLOSINGS if city else _CLOSINGS[:-1]
        before, after = text.pick(closings)
        (
            builder.text("\n\n" + before.format(city=city.group(1) if city else ""))
            .entity(signature, EntityType.DATE, "signature_date", signature_norm)
            .text(after + "\n")
        )
        if text.maybe(_P_SIGNATURE_BLOCK):
            builder.text("\nLe bailleur (lu et approuvé)\nLe locataire (lu et approuvé)\n")
