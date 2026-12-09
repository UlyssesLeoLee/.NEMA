import unittest,numpy as np
from register_multiview import register_view
class RegistrationTest(unittest.TestCase):
    def test_known_similarity(self):
        q={"a":[30,40],"b":[70,40],"c":[50,55],"d":[51,70]}
        p={k:[3*x+100,3*y+100] for k,(x,y) in q.items()};p["d"][1]+=4
        v=register_view(q,p,["a","b","c"],0)
        self.assertAlmostEqual(v["scale"],3.,places=6)
        self.assertAlmostEqual(next(x for x in v["points"] if x["label"]=="d")["target"][1],310.,places=5)
    def test_bad_marks(self):
        with self.assertRaises(ValueError):register_view({"a":[0,0],"b":[1,1]},{"a":[0,0],"b":[1,1]},["a","b"],0)
if __name__=="__main__":unittest.main()
