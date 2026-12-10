import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import watch

SAMPLE = {"data": {"resultList": [{"data": {"item": {"main": {
    "exContent": {"title": "Comandante C40 MK4 九成新", "price": [{"text": "¥"}, {"text": "980"}],
                  "area": "上海", "userNickName": "abc", "itemId": "123", "picUrl": "//img/x.jpg"},
    "clickParam": {"args": {"item_id": "123"}}}}}}, {"bad": 1}]}}

def test_parse():
    (it,) = watch.parse_items(SAMPLE)
    assert it["price"] == 980 and it["id"] == "123" and it["area"] == "上海"

def test_exclude():
    assert watch.excluded("收 C40") and not watch.excluded("Comandante C40")

def test_score_ceiling():
    deal, why = watch.score({"price": 900}, {"q": "__none__", "max_price": 1000})
    assert deal and "trần" in why
    assert not watch.score({"price": 1200}, {"q": "__none__", "max_price": 1000})[0]
