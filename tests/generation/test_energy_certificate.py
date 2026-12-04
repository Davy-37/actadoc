"""Reproducible generation of synthetic energy performance certificates."""

import random
import re
from collections import Counter
from datetime import date
from decimal import Decimal

import pytest
from faker import Faker

from actadoc.generation import (
    DocumentBuilder,
    DocumentType,
    EnergyCertificateGenerator,
    EntityType,
    HeadingStyle,
    TextVariation,
    _energy_certificate,
    document_seed,
    energy_class,
    generate_documents,
    get_generator,
)
from actadoc.generation._energy_certificate import _add_years, _round_to_ten

EXPECTED_ROLES = [
    "owner",
    "diagnostician",
    "living_area",
    "annual_cost_min",
    "annual_cost_max",
    "issue_date",
    "expiry_date",
]


@pytest.fixture(scope="module")
def certificates():
    return generate_documents(DocumentType.ENERGY_CERTIFICATE, n=50, seed=42)


def by_role(doc):
    return {e.role: e for e in doc.ground_truth.entities}


def test_same_seed_gives_identical_documents(certificates):
    again = generate_documents(DocumentType.ENERGY_CERTIFICATE, n=50, seed=42)
    assert [d.model_dump_json() for d in again] == [d.model_dump_json() for d in certificates]


def test_different_seeds_give_different_documents(certificates):
    other = generate_documents(DocumentType.ENERGY_CERTIFICATE, n=50, seed=43)
    assert [d.text for d in other] != [d.text for d in certificates]


def test_documents_within_a_corpus_are_distinct(certificates):
    assert len({d.text for d in certificates}) == len(certificates)


def test_a_document_can_be_regenerated_alone(certificates):
    doc = certificates[5]
    alone = EnergyCertificateGenerator().generate(doc.ground_truth.doc_id, doc.ground_truth.seed)
    assert alone == doc
    assert doc.ground_truth.seed == document_seed(DocumentType.ENERGY_CERTIFICATE, 42, 5)


def test_every_certificate_has_each_expected_entity_once(certificates):
    for doc in certificates:
        roles = [e.role for e in doc.ground_truth.entities]
        assert sorted(roles) == sorted(EXPECTED_ROLES)
        assert roles.index("annual_cost_min") + 1 == roles.index("annual_cost_max")
        assert roles.index("issue_date") + 1 == roles.index("expiry_date")
        assert doc.ground_truth.doc_type is DocumentType.ENERGY_CERTIFICATE


@pytest.fixture(scope="module")
def many_certificates():
    return generate_documents(DocumentType.ENERGY_CERTIFICATE, n=300, seed=3)


def test_entity_order_varies(many_certificates):
    firsts = {doc.ground_truth.entities[0].role for doc in many_certificates}
    assert firsts == {"owner", "living_area", "diagnostician", "issue_date"}


@pytest.mark.parametrize(
    "fragment",
    [
        *_energy_certificate._TITLES,
        *_energy_certificate.CLASS_LABELS,
        "Numéro ADEME",
        "1. ",
        "Chauffage : ",
        "- isolation",
        "en vue de la",
    ],
)
def test_every_variant_appears_in_the_corpus(many_certificates, fragment):
    assert any(fragment in doc.text for doc in many_certificates)


@pytest.mark.parametrize("fragment", ["Chauffage : ", "Travaux|TRAVAUX", "en vue de la|acquéreur"])
def test_optional_parts_are_sometimes_absent(many_certificates, fragment):
    assert any(not re.search(fragment, doc.text) for doc in many_certificates)


def test_no_article_headings(many_certificates):
    assert not any("ARTICLE" in doc.text or "\nI. " in doc.text for doc in many_certificates)


def test_wording_does_not_change_the_values():
    def values(style):
        fake = Faker("fr_FR")
        fake.seed_instance(5)
        builder = DocumentBuilder()
        EnergyCertificateGenerator()._compose(
            builder, fake, random.Random(5), TextVariation(random.Random(style), style=style)
        )
        doc = builder.build(
            doc_id="energy_certificate-00000", doc_type=DocumentType.ENERGY_CERTIFICATE, seed=5
        )
        return {e.role: (e.value, e.normalized) for e in doc.ground_truth.entities}

    reference = values(HeadingStyle.PLAIN)
    for style in HeadingStyle:
        assert values(style) == reference


def test_every_entity_matches_its_span(certificates):
    for doc in certificates:
        doc.ground_truth.check_against(doc.text)


def test_entity_types_per_certificate(certificates):
    counts = Counter(e.label for e in certificates[0].ground_truth.entities)
    assert counts == {
        EntityType.PARTY: 2,
        EntityType.SURFACE: 1,
        EntityType.AMOUNT: 2,
        EntityType.DATE: 2,
    }


def test_business_rules_hold(certificates):
    for doc in certificates:
        roles = by_role(doc)
        assert roles["owner"].value != roles["diagnostician"].value
        assert (
            0
            < Decimal(roles["annual_cost_min"].normalized)
            < Decimal(roles["annual_cost_max"].normalized)
        )
        issued = date.fromisoformat(roles["issue_date"].normalized)
        expires = date.fromisoformat(roles["expiry_date"].normalized)
        assert expires == _add_years(issued, 10)


def test_stated_class_matches_stated_values(many_certificates):
    classes = set()
    for doc in many_certificates:
        (primary_energy,) = re.findall(r"(\d+) kWh/m²/an", doc.text)
        (emissions,) = re.findall(r"(\d+) kg CO2/m²/an", doc.text)
        (stated,) = _energy_certificate.STATED_CLASS.findall(doc.text)
        assert stated == energy_class(Decimal(primary_energy), Decimal(emissions))
        classes.add(stated)
    assert len(classes) >= 4  # the corpus covers several classes, not a single one


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (date(2025, 3, 14), date(2035, 3, 14)),
        (date(2024, 2, 29), date(2034, 2, 28)),  # leap day
    ],
)
def test_add_years(day, expected):
    assert _add_years(day, 10) == expected


@pytest.mark.parametrize(
    ("amount", "expected"),
    [(Decimal("1234"), Decimal("1230")), (Decimal("1235"), Decimal("1240")), (Decimal("4"), 0)],
)
def test_round_to_ten(amount, expected):
    assert _round_to_ten(amount) == expected


def test_generator_is_registered():
    assert isinstance(get_generator("energy_certificate"), EnergyCertificateGenerator)


class _SameNameFirst:
    """Faker stand-in that returns the same name twice before a different one."""

    def __init__(self):
        self._names = iter(["Jean Dupont", "Jean Dupont", "Marie Martin"])

    def name(self):
        return next(self._names, "Paul Petit")

    def company(self):
        return "Diag Conseil"

    def address(self):
        return "1 rue de la Paix\n75002 Paris"


def test_diagnostician_name_is_redrawn_when_equal_to_owner():
    builder = DocumentBuilder()
    EnergyCertificateGenerator()._compose(
        builder, _SameNameFirst(), random.Random(0), TextVariation(random.Random(0))
    )
    doc = builder.build(
        doc_id="energy_certificate-00000", doc_type=DocumentType.ENERGY_CERTIFICATE, seed=0
    )
    roles = by_role(doc)
    assert (roles["owner"].value, roles["diagnostician"].value) == ("Jean Dupont", "Marie Martin")
