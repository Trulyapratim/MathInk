import json
import unittest
from pathlib import Path
import numpy as np
from PIL import Image

from math_ink_engine import MathInkRenderer, ROOT
from validate_math_ink_plan import walk


class MathInkPlanTests(unittest.TestCase):
    def test_formula_uses_structural_radical_and_superscripts(self):
        plan=json.loads((ROOT/'plans/math_ink_plan.json').read_text())
        event=next(e for e in plan['events'] if e['id']=='write_general_2d_distance_formula')
        kinds=[]
        def visit(n):
            kinds.append(n['type'])
            for key in ('children',):
                for c in n.get(key,[]): visit(c)
            for key in ('base','script','radicand','body','numerator','denominator'):
                if key in n: visit(n[key])
        visit(event['layout'])
        self.assertIn('radical',kinds)
        self.assertIn('superscript',kinds)
        self.assertIn('subscript',kinds)
        errors=[]; walk(event['layout'],errors)
        self.assertEqual(errors,[])

    def test_no_sqrt_word_or_caret_fallback_in_math_ink_tree(self):
        plan=json.loads((ROOT/'plans/math_ink_plan.json').read_text())
        event=next(e for e in plan['events'] if e['id']=='write_general_2d_distance_formula')
        def visit(n):
            if n['type'] in {'symbol','operator','text'}:
                self.assertNotIn('sqrt',n['value'].lower())
                self.assertNotIn('^',n['value'])
            for c in n.get('children',[]): visit(c)
            for key in ('base','script','radicand','body'):
                if key in n: visit(n[key])
        visit(event['layout'])


class MathInkRendererTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        plan=json.loads((ROOT/'plans/math_ink_plan.json').read_text())
        event=next(e for e in plan['events'] if e['id']=='write_general_2d_distance_formula')
        cls.bg=Image.open(ROOT/'assets/question_bg.png').convert('RGBA').resize((1280,720),Image.Resampling.LANCZOS)
        cls.renderer=MathInkRenderer((1280,720)).layout(event['layout'],345,590,43)

    def test_zero_progress_shows_only_background(self):
        frame=np.asarray(self.renderer.render_progress(0,self.bg))
        bg=np.asarray(self.bg)
        self.assertTrue(np.array_equal(frame,bg))

    def test_complete_progress_draws_formula(self):
        frame=np.asarray(self.renderer.render_progress(1,self.bg))
        bg=np.asarray(self.bg)
        changed=np.any(frame[:,:,:3]!=bg[:,:,:3],axis=2)
        self.assertGreater(int(changed.sum()),500)

    def test_radical_has_hook_and_vinculum_spanning_radicand(self):
        # One radical creates two vector gestures: the check-shaped hook and
        # the overbar. The bar begins before the radicand and ends after it.
        self.assertEqual(len(self.renderer.paths), 2)
        hook, bar = self.renderer.paths
        self.assertGreater(len(hook['points']), 2)
        self.assertGreater(bar['points'][-1][0], bar['points'][0][0] + 300)

    def test_open_radical_draws_hook_before_radicand(self):
        open_root = {"type": "row", "children": [
            {"type": "symbol", "value": "d"},
            {"type": "operator", "value": "="},
            {"type": "radical_open"}
        ]}
        renderer = MathInkRenderer((1280, 720)).layout(open_root, 100, 200, 30)
        self.assertEqual(len(renderer.paths), 2)  # hook + short starter vinculum
        self.assertGreater(renderer.paths[0]["points"][-1][0], renderer.paths[0]["points"][0][0])
        frame = np.asarray(renderer.render_progress(1, self.bg))
        self.assertTrue(np.any(frame[:, :, :3] != np.asarray(self.bg)[:, :, :3]))

    def test_question_aspect_ratio_is_preserved(self):
        with Image.open(ROOT/'assets/question_bg.png') as source:
            self.assertAlmostEqual(source.width/source.height,16/9,places=5)
        self.assertEqual(self.renderer.width,self.renderer.height*16/9)


if __name__=='__main__': unittest.main()
