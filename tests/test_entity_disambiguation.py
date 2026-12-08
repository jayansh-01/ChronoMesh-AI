
import pytest

from core.retrieval import identify_query_entities


MEMORIES = [
    {"subject": "Server Atlas"},
    {"subject": "Server Atlas Backup"},
    {"subject": "Server Atlas Testing"},
    {"subject": "Server Altas"},
    {"subject": "Project Orion"},
    {"subject": "Project Orion Plus"},
    {"subject": "Database Mercury"},
    {"subject": "Database Mercury Replica"}
]


@pytest.mark.parametrize(
    "query, expected",
    [
        (
            "Which Python version does Server Atlas use?",
            {"server atlas"}
        ),
        (
            "Which Python version does Server Atlas Backup use?",
            {"server atlas backup"}
        ),
        (
            "What is running on Server Atlas Testing?",
            {"server atlas testing"}
        ),
        (
            "What does Server Altas use?",
            {"server altas"}
        ),
        (
            "What is the status of Project Orion Plus?",
            {"project orion plus"}
        ),
        (
            "What is the status of Project Orion?",
            {"project orion"}
        ),
        (
            "Which version does Database Mercury Replica use?",
            {"database mercury replica"}
        ),
        (
            "Compare Server Atlas and Server Atlas Backup.",
            {"server atlas", "server atlas backup"}
        ),
        (
            "Compare Project Orion Plus with Project Orion.",
            {"project orion", "project orion plus"}
        ),
        (
            "SERVER ATLAS BACKUP",
            {"server atlas backup"}
        ),
        (
            "Server   Atlas   Backup",
            {"server atlas backup"}
        ),
        (
            "What is the weather forecast?",
            set()
        ),
        (
            "Which Python version does Server Unknown use?",
            set()
        ),
        (
            "Server Atlases uses Python.",
            set()
        )
    ]
)
def test_entity_disambiguation(query, expected):

    result = identify_query_entities(
        query,
        MEMORIES
    )

    assert result == expected


def test_empty_memory_collection():

    assert identify_query_entities(
        "Server Atlas",
        []
    ) == set()


def test_missing_subject():

    assert identify_query_entities(
        "Server Atlas",
        [{}, {"subject": ""}]
    ) == set()
