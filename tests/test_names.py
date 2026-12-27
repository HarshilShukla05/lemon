import pytest

from lemon.speech.names import right_names


@pytest.mark.parametrize(
    "heard", ["Harshal", "Harshel", "Harshall", "Hashil", "Hashir", "harsh heal", "Harsh", "Harshil", "Hershel"]
)
def test_the_ears_know_harshil(heard):
    assert right_names(f"Can I talk to {heard}?") == "Can I talk to Harshil?"


@pytest.mark.parametrize(
    "text",
    ["That is a harsh word.", "The feedback was harsh all day.", "We use a hash table.", "Is harsh weather a problem?"],
)
def test_other_words_stay(text):
    assert right_names(text) == text
