"""Synthetic, small input for the frozen GUI preflight; never real inventory."""
from pathlib import Path
import xml.etree.ElementTree as ET


def write_fixture(directory: Path):
    data = {'schema': 1, 'snapshot_id': '44444444-4444-4444-4444-444444444444',
            'avatar_id': '55555555-5555-5555-5555-555555555555', 'grid': 'Second Life',
            'items': [{'id': '11111111-1111-1111-1111-111111111111',
                       'name': 'Rote Jacke', 'folder': 'Kleidung', 'kind': 'clothing'}],
            'outfits': [], 'images': []}
    def value(item):
        if isinstance(item, dict):
            node = ET.Element('map')
            for key, child in item.items():
                ET.SubElement(node, 'key').text = key; node.append(value(child))
        elif isinstance(item, list):
            node = ET.Element('array')
            for child in item: node.append(value(child))
        else:
            node = ET.Element('integer' if isinstance(item, int) else 'string'); node.text = str(item)
        return node
    root = ET.Element('llsd'); root.append(value(data))
    path = directory / 'catalogue.xml'; path.write_bytes(ET.tostring(root, encoding='utf-8', xml_declaration=True))
    return path
