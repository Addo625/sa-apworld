"""Every YAML in examples/ generates and fills (WorldTestBase's own tests run once per file)."""
from pathlib import Path

from Utils import parse_yaml

from .. import DISPLAY_NAME
from .. import test as bases

# Through the dev junction/symlink to the repo; a built .apworld has no examples (or tests).
EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def example_case(path):
	options = parse_yaml(path.read_text(encoding="utf-8"))[DISPLAY_NAME]
	# The test base turns spell_card_keys off unless asked; an example leaving it out means the default (on).
	return type(f"TestExample_{path.stem}", (bases.TH11TestBase,), {"options": {"spell_card_keys": True, **options}})


for _path in sorted(EXAMPLES.glob("*.yaml")):
	globals()[f"TestExample_{_path.stem}"] = example_case(_path)


class TestExamplesApplied(bases.TH11TestBase):
	options = example_case(EXAMPLES / "traps.yaml").options

	def test_traps_example_is_all_traps(self):
		"""The YAML's options reach the world (not silently dropped): traps 100 leaves no +0.05 Power filler."""
		names = [item.name for item in self.multiworld.itempool if item.player == self.player]
		self.assertNotIn("+0.05 Power", names)
		self.assertEqual(self.world.options.trap_duration.value, 30)
