"""Tests for packaged mapping data and typed model construction."""

import json
import zipfile
from importlib.resources import files
from pathlib import Path

from cml2gns.models.cml_model import CMLInterface, CMLNode, CMLTopology
from cml2gns.models.gns3_model import GNS3Drawing, GNS3Node
from cml2gns.utils.config import DEFAULT_NODE_MAPPINGS, load_default_node_mappings


def test_default_mappings_load_from_package_json():
    resource = files("cml2gns").joinpath("data/default_node_mappings.json")
    packaged = json.loads(resource.read_text(encoding="utf-8"))
    assert packaged == DEFAULT_NODE_MAPPINGS
    assert load_default_node_mappings() == DEFAULT_NODE_MAPPINGS
    assert "iosv" in DEFAULT_NODE_MAPPINGS
    assert DEFAULT_NODE_MAPPINGS["iosv"]["gns3_template"] == "Cisco IOSv"


def test_cml_models_remain_constructible_with_legacy_kwargs():
    topology = CMLTopology(name="lab")
    node = CMLNode(id="n1", label="R1", node_type="iosv", configuration="hostname R1")
    iface = CMLInterface(id="i0", label="Gi0/0", slot=0, iface_type="physical")
    node.add_interface(iface)
    topology.add_node(node)

    assert topology.nodes["n1"].configuration == "hostname R1"
    assert topology.nodes["n1"].interfaces[0].type == "physical"
    assert topology.to_dict()["lab"]["nodes"][0]["interfaces"][0]["type"] == "physical"


def test_gns3_models_keep_generated_defaults():
    node = GNS3Node(name="R1", node_type="qemu", node_id="id1")
    drawing = GNS3Drawing(svg="<svg/>")
    assert node.symbol == ":/symbols/classic/computer.svg"
    assert node.properties == {}
    assert drawing.drawing_id
    assert drawing.to_dict()["svg"] == "<svg/>"


def test_built_wheel_includes_mapping_data(tmp_path):
    import subprocess
    import sys

    subprocess.run(
        [sys.executable, "-m", "build", "--wheel", "--outdir", str(tmp_path)],
        check=True,
        cwd=Path(__file__).resolve().parents[1],
    )
    wheel = next(tmp_path.glob("*.whl"))
    with zipfile.ZipFile(wheel) as archive:
        names = set(archive.namelist())
    assert "cml2gns/data/default_node_mappings.json" in names
    assert "cml2gns/py.typed" in names
