"""Generator of synthetic sale agreements (compromis de vente) for flats."""

from __future__ import annotations

import random
import string
from datetime import date, timedelta
from decimal import Decimal

from faker import Faker

from actadoc.generation._base import DocumentGenerator, register_generator
from actadoc.generation._builder import DocumentBuilder
from actadoc.generation._energy_classes import energy_class
from actadoc.generation._formats import (
    city_of,
    format_amount,
    format_cadastral_reference,
    format_date,
    format_surface,
)
from actadoc.generation._schema import DocumentType, EntityType
from actadoc.generation._variation import TextVariation

# Range of signature dates, fixed so that the corpus does not depend on the run date.
_FIRST_SIGNATURE = date(2024, 1, 1)
_SIGNATURE_SPAN_DAYS = 900
# Delay between the agreement and the authentic deed, in days (usually two to four months).
_DEED_DELAY_DAYS = (60, 121)

_LOAN_CONTINGENCIES = (
    "La présente vente est conclue sous la condition suspensive de l'obtention par "
    "l'acquéreur d'un ou plusieurs prêts dans un délai de quarante-cinq jours ; à défaut, "
    "le présent compromis sera caduc et le dépôt de garantie restitué à l'acquéreur.",
    "Les présentes sont soumises à la condition suspensive de l'obtention d'un financement "
    "bancaire par l'acquéreur ; si cette condition n'est pas réalisée dans le délai de "
    "soixante jours, chacune des parties sera libérée de ses engagements.",
)


# Wording variants: each tuple holds equivalent phrasings, one is chosen per
# document by its TextVariation. Templates around entities are split into
# (before, between, after) pieces.
_TITLES = (
    "COMPROMIS DE VENTE",
    "PROMESSE SYNALLAGMATIQUE DE VENTE",
    "AVANT-CONTRAT DE VENTE",
    "COMPROMIS DE VENTE D'UN APPARTEMENT",
)
_SUBTITLES = (
    "Lot de copropriété à usage d'habitation",
    "Vente d'un appartement en copropriété",
    "Bien soumis au statut de la copropriété (loi n° 65-557 du 10 juillet 1965)",
)
_PARTIES = (
    (
        "Entre les soussignés :\n- ",
        ", ci-après dénommé(e) « le vendeur » ;\n- ",
        ", ci-après dénommé(e) « l'acquéreur ».",
    ),
    ("Vendeur : ", "\nAcquéreur : ", ""),
    (
        "",
        ", ci-après « le vendeur », d'une part,\net ",
        ", ci-après « l'acquéreur », d'autre part.",
    ),
)
_PROPERTY = (
    (
        "Un appartement situé {address}, figurant au cadastre ",
        ".\nSuperficie de la partie privative (loi n° 96-1107 du 18 décembre 1996, "
        "dite loi Carrez) : ",
        ".",
    ),
    ("Adresse : {address}\nRéférence cadastrale : ", "\nSurface Carrez : ", ""),
    (
        "Le vendeur vend à l'acquéreur un appartement situé {address}, cadastré ",
        ", d'une superficie privative de ",
        " au sens de la loi Carrez.",
    ),
)
_PRICE = (
    ("La vente est consentie et acceptée moyennant le prix de ", "."),
    ("Prix de vente : ", ", payable comptant le jour de l'acte authentique."),
    ("Les parties sont convenues d'un prix de ", ", frais de notaire en sus."),
)
_DEPOSIT = (
    ("L'acquéreur verse ce jour la somme de ", ", qui s'imputera sur le prix."),
    ("Dépôt de garantie : ", ", versé entre les mains du notaire."),
    (
        "À titre de dépôt de garantie, l'acquéreur verse la somme de ",
        ", à valoir sur le prix de vente.",
    ),
)
_DEED = (
    ("L'acte authentique sera signé au plus tard le ", "."),
    ("Date limite de signature de l'acte authentique : ", ""),
    ("La réitération par acte authentique interviendra au plus tard le ", "."),
)
_RETRACTION = (
    "L'acquéreur bénéficie d'un délai de rétractation de dix jours (article L. 271-1 "
    "du code de la construction et de l'habitation).",
    "Conformément à l'article L. 271-1 du code de la construction et de l'habitation, "
    "l'acquéreur peut se rétracter dans un délai de dix jours.",
)
_CLOSINGS = (
    ("Fait le ", ", en deux exemplaires originaux."),
    ("Signé le ", "."),
    ("Fait à {city}, le ", ", en autant d'exemplaires que de parties."),
)

# Optional parts are included with these probabilities.
_P_LOT = 0.5
_P_HABITABLE_AREA = 0.4
_P_DEPOSIT_WITHOUT_HEADING = 0.3
_P_DIAGNOSTICS = 0.5
_P_RETRACTION = 0.5
_P_NOTARY = 0.5
_P_SIGNATURE_BLOCK = 0.6


@register_generator(DocumentType.SALE_AGREEMENT)
class SaleAgreementGenerator(DocumentGenerator):
    """Generate sale agreements for a flat in a co-ownership building.

    Entities produced: seller and buyer (``party``), cadastral reference
    (``cadastral_reference``), Carrez living area (``surface``), price and
    deposit (``amount``), loan contingency clause (``termination_clause``),
    deed deadline and signature date (``date``). Each appears exactly once.

    The wording varies between documents: title, heading numbering,
    phrasings, whether the deposit has its own section, the order of the
    loan contingency and deed sections, and optional parts that are not
    annotated (lot number, habitable area besides the Carrez area, energy
    class, withdrawal period, notary's name). The seller always comes before
    the buyer and the signature date ends the document.

    The deposit is 5 % to 10 % of the price, the usual range. The authentic
    deed must be signed 60 to 120 days after the agreement.

    Parameters
    ----------
    locale : str, default="fr_FR"
        Faker locale used for names and addresses.

    Notes
    -----
    The loan contingency is a *condition suspensive*: if it fails, the sale
    never takes effect. It is labelled ``termination_clause`` because, like a
    termination clause, it is the clause that makes the contract fall; the
    distinction is documented in ``LIMITATIONS.md``.
    """

    def _compose(
        self, builder: DocumentBuilder, fake: Faker, rng: random.Random, text: TextVariation
    ) -> None:
        """Write a sale agreement into ``builder``."""
        # Values: drawn in a fixed order from ``fake`` and ``rng``.
        seller = fake.name()
        buyer = fake.name()
        while buyer == seller:
            buyer = fake.name()
        address = fake.address().replace("\n", ", ")

        section = "".join(rng.choices(string.ascii_uppercase, k=rng.choice((1, 2))))
        cadastre, cadastre_norm = format_cadastral_reference(section, rng.randrange(1, 10000))
        surface_value = Decimal(rng.randrange(150, 1500)) / 10
        surface, surface_norm = format_surface(surface_value)
        price_value = Decimal(rng.randrange(80, 901) * 1000)
        price, price_norm = format_amount(price_value)
        deposit, deposit_norm = format_amount(price_value * rng.randrange(5, 11) / 100)

        signed_on = _FIRST_SIGNATURE + timedelta(days=rng.randrange(_SIGNATURE_SPAN_DAYS))
        deed_by = signed_on + timedelta(days=rng.randrange(*_DEED_DELAY_DAYS))
        signature, signature_norm = format_date(signed_on)
        deadline, deadline_norm = format_date(deed_by)
        contingency = rng.choice(_LOAN_CONTINGENCIES)

        # Wording and layout: drawn from ``text`` only (and ``fake`` after the values).
        heading = text.heading(
            text.pick(("Désignation des parties", "Les parties", "Identification des parties"))
        )
        builder.text(f"{text.pick(_TITLES)}\n{text.pick(_SUBTITLES)}\n\n{heading}\n")
        before, between, after = text.pick(_PARTIES)
        (
            builder.text(before)
            .entity(seller, EntityType.PARTY, "seller")
            .text(between)
            .entity(buyer, EntityType.PARTY, "buyer")
            .text(after + "\n\n")
        )

        heading = text.heading(
            text.pick(("Désignation du bien", "Description du bien", "Objet de la vente"))
        )
        before, between, after = text.pick(_PROPERTY)
        builder.text(f"{heading}\n")
        if text.maybe(_P_LOT):
            lot = text.rng.randrange(1, 200)
            shares = text.rng.randrange(50, 900)
            builder.text(f"Lot n° {lot} et les {shares}/10 000es des parties communes générales.\n")
        (
            builder.text(before.format(address=address))
            .entity(cadastre, EntityType.CADASTRAL_REFERENCE, "cadastral_reference", cadastre_norm)
            .text(between)
            .entity(surface, EntityType.SURFACE, "living_area", surface_norm)
            .text(after)
        )
        if text.maybe(_P_HABITABLE_AREA):
            habitable, _ = format_surface(surface_value + Decimal(text.rng.randrange(5, 80)) / 10)
            builder.text(f"\nSurface habitable : {habitable}.")
        builder.text("\n\n")

        heading = text.heading(text.pick(("Prix", "Prix de vente", "Conditions financières")))
        before, after = text.pick(_PRICE)
        (
            builder.text(f"{heading}\n{before}")
            .entity(price, EntityType.AMOUNT, "price", price_norm)
            .text(after)
        )
        if text.maybe(_P_DEPOSIT_WITHOUT_HEADING):
            builder.text("\n")
        else:
            heading = text.heading(text.pick(("Dépôt de garantie", "Séquestre")))
            builder.text(f"\n\n{heading}\n")
        before, after = text.pick(_DEPOSIT)
        (
            builder.text(before)
            .entity(deposit, EntityType.AMOUNT, "deposit", deposit_norm)
            .text(after + "\n\n")
        )

        if text.maybe(_P_DIAGNOSTICS):
            consumption = Decimal(text.rng.randrange(50, 450))
            emissions = Decimal(text.rng.randrange(3, 90))
            heading = text.heading(text.pick(("Diagnostics techniques", "Dossier de diagnostic")))
            builder.text(
                f"{heading}\nDiagnostic de performance énergétique : classe "
                f"{energy_class(consumption, emissions)} ({consumption} kWh/m²/an).\n\n"
            )

        for part in text.shuffled(("contingency", "deed")):
            if part == "contingency":
                heading = text.heading(
                    text.pick(
                        ("Condition suspensive", "Condition suspensive de prêt", "Financement")
                    )
                )
                (
                    builder.text(f"{heading}\n")
                    .entity(contingency, EntityType.TERMINATION_CLAUSE, "loan_contingency")
                    .text("\n\n")
                )
                continue
            heading = text.heading(
                text.pick(("Réitération", "Signature de l'acte authentique", "Date de réalisation"))
            )
            before, after = text.pick(_DEED)
            (
                builder.text(f"{heading}\n{before}")
                .entity(deadline, EntityType.DATE, "deed_deadline", deadline_norm)
                .text(after)
            )
            if text.maybe(_P_NOTARY):
                builder.text(f" L'acte sera reçu par Maître {fake.last_name()}, notaire.")
            builder.text("\n\n")

        if text.maybe(_P_RETRACTION):
            heading = text.heading("Délai de rétractation")
            builder.text(f"{heading}\n{text.pick(_RETRACTION)}\n\n")

        city = city_of(address)
        before, after = text.pick(_CLOSINGS if city else _CLOSINGS[:-1])
        (
            builder.text(before.format(city=city))
            .entity(signature, EntityType.DATE, "signature_date", signature_norm)
            .text(after + "\n")
        )
        if text.maybe(_P_SIGNATURE_BLOCK):
            builder.text("\nLe vendeur (lu et approuvé)\nL'acquéreur (lu et approuvé)\n")
