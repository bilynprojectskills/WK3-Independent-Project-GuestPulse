"""Tests for app.py, the web app. Test mode only: fake LLM and fake Trello, no internet, no files written."""

from streamlit.testing.v1 import AppTest


def open_sample(name):
    at = AppTest.from_file("../app.py", default_timeout=60)
    at.run()
    at.toggle(key="slow").set_value(False).run()  # no pauses in tests
    at.selectbox(key="sample").set_value(name).run()
    return at


def page_text(at):
    return " ".join(m.value for m in at.markdown)


def metrics(at):
    return dict((m.label, m.value) for m in at.metric)


def test_sample_data_comes_with_its_booking_export():
    at = open_sample("One review for every team (6 reviews)")
    text = page_text(at)
    assert "Booking system connected" in text  # the sample brings its booking file
    assert "6 reviews ready" in text


def test_one_click_runs_every_review_that_passed_the_privacy_scan():
    at = open_sample("One review for every team (6 reviews)")
    assert "6 passed the privacy scan" in page_text(at)
    assert at.button(key="go").label == "Approve 6 review(s) and run the test"
    at.button(key="go").click().run()
    assert not at.exception
    result = metrics(at)
    assert result["New cards"] == "6"
    assert result["Tokens"] == "0"
    assert "6 new card(s) for 6 team(s)" in page_text(at)


def test_result_table_shows_the_guest_name():
    at = open_sample("Demo: missing laptop and cold breakfast")
    at.button(key="go").click().run()
    table = at.dataframe[0].value
    assert list(table["Guest"]) == ["Daniel Brooks"]  # made-up name from the review file


def test_flagged_review_is_held_unless_the_person_sends_it():
    at = open_sample("Demo: missing laptop and cold breakfast")
    assert "1 passed the privacy scan" in page_text(at)
    assert "need a look" not in page_text(at)
    at = open_sample("Real Kaggle reviews, private file (100 reviews)") if any(
        "Real Kaggle" in option for option in at.selectbox(key="sample").options) else None
    if at is not None:  # only on the owner's computer, where the private file exists
        assert "need a look" in page_text(at)
        assert len(at.expander) >= 1


def test_live_button_says_exactly_what_it_will_do():
    at = open_sample("Demo: missing laptop and cold breakfast")
    at.toggle(key="live").set_value(True).run()
    assert at.button(key="go").label == "Approve 1 review(s) and create Trello cards"
    assert not at.button(key="go").disabled
