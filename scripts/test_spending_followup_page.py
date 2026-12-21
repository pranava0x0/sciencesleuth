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
        self.assertIn("not invoice or receiving quantities",text)
        self.assertIn("still marked",text)
        self.assertIn("different deliveries",text.lower())
if __name__=="__main__":unittest.main()
