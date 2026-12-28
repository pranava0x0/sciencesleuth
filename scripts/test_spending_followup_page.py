import re,unittest
from html.parser import HTMLParser
from dc_spending_followup_page import school_block,methods_block
class Blocks(HTMLParser):
    def __init__(self):
        super().__init__();self.paragraphs=[];self.current=None;self.tables=0;self.captions=0
    def handle_starttag(self,tag,attrs):
        if tag=="p":self.current={"text":"","linked":False}
        if tag=="a" and self.current is not None:self.current["linked"]=True
        if tag=="table":self.tables+=1
        if tag=="caption":self.captions+=1
    def handle_data(self,data):
        if self.current is not None:self.current["text"]+=data
    def handle_endtag(self,tag):
        if tag=="p" and self.current is not None:self.paragraphs.append(self.current);self.current=None
class Citations(unittest.TestCase):
    def test_numerical_paragraphs_and_tables_have_nearby_sources(self):
        for block in (school_block(),methods_block()):
            parsed=Blocks();parsed.feed(block)
            for p in parsed.paragraphs:
                if re.search(r"\d",p["text"]):self.assertTrue(p["linked"],p["text"])
            self.assertEqual(parsed.tables,parsed.captions)
    def test_missing_receipts_not_reported_as_verified_delivery(self):
        text=school_block()
        self.assertIn("does not measure invoiced or delivered units",text)
        self.assertIn("Recorded order status",text)
        self.assertIn("different deliveries",text.lower())
    def test_discrepancies_are_not_rendered_as_success(self):
        import copy
        from unittest.mock import patch
        import dc_spending_followup_page as page
        original=page.read
        result=copy.deepcopy(original("dc-school-reconciliation.json"))
        result["bulk"].update(totals_equal=False,voucher_total_usd="13478555.40",hypothetical_bundle_units=None)
        result["dunbar"]["quantities_equal"]=False
        with patch.object(page,"read",side_effect=lambda name: result if name=="dc-school-reconciliation.json" else original(name)):
            text=page.school_block()
        self.assertIn("The totals differ",text)
        self.assertIn("does not reproduce",text)
        self.assertIn("disagree on quantities",text)
        self.assertNotIn("totals all equal",text)
    def test_voucher_equivalents_use_the_price_record(self):
        import copy
        from unittest.mock import patch
        import dc_spending_followup_page as page
        original=page.read
        prices=copy.deepcopy(original("dc-school-price-audit.json"))
        prices["bulk"]["bundle_usd"]="1848.80"
        with patch.object(page,"read",side_effect=lambda name: prices if name=="dc-school-price-audit.json" else original(name)):
            text=page.school_block()
        self.assertIn("$1,848.80</td><td>1</td>",text)
if __name__=="__main__":unittest.main()
