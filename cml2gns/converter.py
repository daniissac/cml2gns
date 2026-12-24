"""
Main converter module for cml2gns.

``Converter`` remains the public orchestration interface. File detection,
parsing, and live deployment live in focused helper modules.
"""

from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import Any

from cml2gns.deployer import deploy_topology, server_endpoint
from cml2gns.generators.cml_generator import CMLGenerator
from cml2gns.generators.containerlab_generator import ContainerlabGenerator
from cml2gns.generators.gns3_generator import GNS3Generator
from cml2gns.parsers.cml_parser import CMLParser
from cml2gns.parsers.gns3_parser import GNS3Parser
from cml2gns.parsers.virl_parser import VIRLParser
from cml2gns.pipeline import detect_file_type, parse_topology, unmapped_node_types
from cml2gns.utils.config import GNS3_VERSION_REVISIONS, validate_node_mappings
from cml2gns.utils.node_mappings import map_nodes
from cml2gns.utils.topology_diff import diff_topologies
from cml2gns.utils.validators import validate_topology
from cml2gns.utils.visualizer import visualize_topology

logger = logging.getLogger(__name__)


class Converter:
    """
    Core converter class that orchestrates the conversion process.
    """

    def __init__(
        self,
        node_mappings: dict[str, Any] | None = None,
        strict: bool = False,
        gns3_version: str | None = None,
        normalize_configs: bool = False,
    ) -> None:
        """
        Args:
            node_mappings (dict): Custom node mappings configuration
            strict (bool): If True, fail on unmapped node types instead of
                using a generic fallback.
            gns3_version (str): Target GNS3 version family (e.g. "2.0", "2.2").
            normalize_configs (bool): Apply the opt-in, non-destructive config
                normalization rules before writing sidecar config files.
        """
        self.node_mappings = node_mappings if node_mappings is not None else {}
        validate_node_mappings(self.node_mappings, require_template=True)
        self.strict = strict
        self.cml_parser = CMLParser()
        self.virl_parser = VIRLParser()

        gen_version = None
        gen_revision = None
        if gns3_version and gns3_version in GNS3_VERSION_REVISIONS:
            info = GNS3_VERSION_REVISIONS[gns3_version]
            gen_version = info["default_version"]
            gen_revision = info["revision"]

        config_transformer = None
        if normalize_configs:
            from cml2gns.utils.config_transform import ConfigTransformer

            config_transformer = ConfigTransformer()

        self.gns3_generator = GNS3Generator(
            gns3_version=gen_version,
            gns3_revision=gen_revision,
            config_transformer=config_transformer,
        )

    def _detect_file_type(self, input_file: str | Path) -> str:
        """
        Detect if the input file is CML, VIRL, or GNS3 format.

        Returns:
            str: "cml", "virl", or "gns3"
        """
        return detect_file_type(input_file)

    def _parse(self, input_file: str | Path) -> tuple[Any, str]:
        """Parse an input file and return the topology and detected file type."""
        return parse_topology(
            input_file,
            cml_parser=self.cml_parser,
            virl_parser=self.virl_parser,
        )

    def validate_file(self, input_file: str | Path) -> dict[str, Any]:
        """
        Parse and validate a CML/VIRL file without converting it.
        """
        topology, file_type = self._parse(input_file)
        validate_topology(topology)
        unmapped = unmapped_node_types(topology, self.node_mappings)

        return {
            "file_type": file_type,
            "topology_name": topology.name,
            "node_count": len(topology.nodes),
            "link_count": len(topology.links),
            "unmapped_types": sorted(unmapped),
        }

    def convert(
        self,
        input_file: str | Path,
        output_dir: str | Path,
        dry_run: bool = False,
        portable: bool = False,
    ) -> dict[str, Any]:
        """
        Convert a CML/VIRL file to GNS3 project.
        """
        input_path = Path(input_file)
        output_path = Path(output_dir)

        logger.info(f"Starting conversion of {input_path} to {output_path}")

        topology, _ = self._parse(input_path)
        validate_topology(topology)
        mapped_topology = map_nodes(topology, self.node_mappings)

        unmapped = unmapped_node_types(mapped_topology, self.node_mappings)

        if unmapped and self.strict:
            raise ValueError(
                f"Strict mode: unmapped node types found: {', '.join(sorted(unmapped))}. "
                f"Add them to a custom mapping file and pass it with --mapping."
            )

        if dry_run:
            return {
                "project_file": None,
                "node_count": len(mapped_topology.nodes),
                "link_count": len(mapped_topology.links),
                "unmapped_types": sorted(unmapped),
                "dry_run": True,
            }

        project_uuid = str(uuid.uuid4())
        result = self.gns3_generator.generate(
            mapped_topology,
            output_path,
            project_uuid,
            portable=portable,
        )
        result["unmapped_types"] = sorted(unmapped)

        logger.info(
            f"Conversion complete. Created {result['node_count']} nodes and {result['link_count']} links"
        )
        return result

    def diff(self, file_a: str | Path, file_b: str | Path) -> dict[str, Any]:
        """
        Compare two topology files and return a diff report.

        Both files can be in any supported format (CML, VIRL, GNS3,
        containerlab).
        """
        topo_a, _ = self._parse(file_a)
        topo_b, _ = self._parse(file_b)
        return diff_topologies(
            topo_a,
            topo_b,
            label_a=str(file_a),
            label_b=str(file_b),
        )

    def visualize(self, input_file: str | Path) -> str:
        """Return an ASCII visualization of a topology file."""
        topology, _ = self._parse(input_file)
        return visualize_topology(topology)

    def export_containerlab(
        self, input_file: str | Path, output_file: str | Path
    ) -> dict[str, Any]:
        """Convert any supported topology file to containerlab .clab.yml."""
        topology, _ = self._parse(input_file)
        validate_topology(topology)
        mapped_topology = map_nodes(topology, self.node_mappings)

        generator = ContainerlabGenerator()
        return generator.generate(mapped_topology, output_file)

    def reverse_convert(
        self, input_file: str | Path, output_file: str | Path
    ) -> dict[str, Any]:
        """
        Convert a GNS3 project file back to CML YAML.
        """
        input_path = Path(input_file)
        output_path = Path(output_file)

        topology = GNS3Parser().parse(input_path)
        validate_topology(topology)

        generator = CMLGenerator()
        result = generator.generate(topology, output_path)

        logger.info(
            f"Reverse conversion complete. Wrote {result['node_count']} nodes "
            f"and {result['link_count']} links to {output_path}"
        )
        return result

    def deploy(
        self,
        input_file: str | Path,
        client: Any,
        project_name: str | None = None,
        rollback_on_error: bool = True,
    ) -> dict[str, Any]:
        """Create a runnable project on a GNS3 server from installed templates."""
        return deploy_topology(
            input_file,
            client,
            self.node_mappings,
            project_name=project_name,
            rollback_on_error=rollback_on_error,
            cml_parser=self.cml_parser,
            virl_parser=self.virl_parser,
        )

    @staticmethod
    def _server_endpoint(server_node: dict[str, Any], interface: Any) -> dict[str, Any]:
        """Resolve a CML interface label to a server node adapter/port pair."""
        return server_endpoint(server_node, interface)
