"""Conservative extraction defect heuristic; does not certify other pages as readable."""
def garbled_native(text):
 controls=sum(ord(c)<32 and c not in '\n\r\t' for c in text)
 return (controls>=5 and controls/max(len(text),1)>.015) or text.count('\ufffd')>=3
