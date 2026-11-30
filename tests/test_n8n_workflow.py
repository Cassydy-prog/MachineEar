"""Tests for n8n/machineear_report_approval.json workflow structure and approval boundaries."""

import json
from pathlib import Path
import unittest

from machineear.paths import ROOT


class N8nWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        workflow_path = ROOT / "n8n" / "machineear_report_approval.json"
        cls.workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
        cls.nodes = {node["name"]: node for node in cls.workflow["nodes"]}
        cls.connections = cls.workflow["connections"]

    def test_only_designated_node_sends_post_request(self):
        """1. the only node that sends a POST request is 'WRITE - Regenerate report'."""
        post_nodes = []
        for node in self.workflow["nodes"]:
            if node["type"] == "n8n-nodes-base.httpRequest":
                params = node.get("parameters", {})
                method = params.get("method", "GET").upper()
                if method == "POST":
                    post_nodes.append(node["name"])
        self.assertEqual(post_nodes, ["WRITE - Regenerate report"])

    def test_write_node_reachable_only_from_approved_true_branch(self):
        """2. it is reachable only from output 0 (true branch) of the 'Approved?' IF node."""
        write_node_name = "WRITE - Regenerate report"
        incoming = []
        for src_name, conns in self.connections.items():
            for main_output_index, targets in enumerate(conns.get("main", [])):
                for target in targets:
                    if target["node"] == write_node_name:
                        incoming.append((src_name, main_output_index))
        
        self.assertEqual(len(incoming), 1)
        src_name, output_idx = incoming[0]
        self.assertEqual(src_name, "Approved?")
        self.assertEqual(output_idx, 0)

    def test_approved_conditions_and_combinator(self):
        """3. 'Approved?' requires both the Decision to start with 'Approve' and
        'Applicability checked' to start with 'Yes' (combinator 'and')."""
        approved_node = self.nodes["Approved?"]
        conditions = approved_node["parameters"]["conditions"]
        self.assertEqual(conditions["combinator"], "and")
        conds = conditions["conditions"]
        self.assertEqual(len(conds), 2)
        
        # Check condition 1: Decision starts with Approve
        c1 = conds[0]
        self.assertIn("Decision", c1["leftValue"])
        self.assertEqual(c1["rightValue"], "Approve")
        self.assertEqual(c1["operator"]["operation"], "startsWith")

        # Check condition 2: Applicability checked starts with Yes
        c2 = conds[1]
        self.assertIn("Applicability checked", c2["leftValue"])
        self.assertEqual(c2["rightValue"], "Yes")
        self.assertEqual(c2["operator"]["operation"], "startsWith")

    def test_rejected_and_not_found_branches_end_on_completion_nodes(self):
        """4. false outputs of conditional nodes connect to their respective completion nodes and never reach WRITE."""
        write_node_name = "WRITE - Regenerate report"

        # Check output 1 of "Approved?" connects only to "End - rejected"
        approved_conns = self.connections.get("Approved?", {}).get("main", [])
        self.assertGreaterEqual(len(approved_conns), 2)
        false_approved_targets = approved_conns[1]
        self.assertEqual(len(false_approved_targets), 1)
        self.assertEqual(false_approved_targets[0]["node"], "End - rejected")

        # Check output 1 of "Analysis found?" connects only to "End - not found"
        analysis_conns = self.connections.get("Analysis found?", {}).get("main", [])
        self.assertGreaterEqual(len(analysis_conns), 2)
        false_analysis_targets = analysis_conns[1]
        self.assertEqual(len(false_analysis_targets), 1)
        self.assertEqual(false_analysis_targets[0]["node"], "End - not found")

        graph = {}
        for src_name, conns in self.connections.items():
            graph[src_name] = []
            for targets in conns.get("main", []):
                for target in targets:
                    graph[src_name].append(target["node"])

        def can_reach(start_node, target_node):
            visited = set()
            stack = [start_node]
            while stack:
                curr = stack.pop()
                if curr == target_node:
                    return True
                if curr not in visited:
                    visited.add(curr)
                    for nxt in graph.get(curr, []):
                        stack.append(nxt)
            return False

        self.assertFalse(can_reach("End - not found", write_node_name))
        self.assertFalse(can_reach("End - rejected", write_node_name))

        # Verify that these nodes are completion form nodes
        for end_node_name in ("End - not found", "End - rejected"):
            node = self.nodes[end_node_name]
            self.assertEqual(node["type"], "n8n-nodes-base.form")
            self.assertEqual(node["parameters"].get("operation"), "completion")
