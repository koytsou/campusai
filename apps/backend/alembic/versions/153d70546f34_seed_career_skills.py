"""seed career skills

Revision ID: 153d70546f34
Revises: b41ed73dd2a9
Create Date: 2026-03-05 16:46:37.155696

"""
from __future__ import annotations

from typing import Sequence, Union
import json

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "153d70546f34"
down_revision: Union[str, Sequence[str], None] = "b41ed73dd2a9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()

    skills = [
        {
            "name": "Networking Basics",
            "slug": "networking_basics",
            "category": "networks",
            "aliases": ["δικτύωση", "δικτυα", "networking", "networks basics", "βασικά δικτύων"],
            "description": "Core networking concepts (OSI, LAN/WAN, common devices).",
        },
        {
            "name": "TCP/IP",
            "slug": "tcp_ip",
            "category": "networks",
            "aliases": ["tcp/ip", "tcp ip", "ip", "internet protocol"],
            "description": "IP addressing, TCP/UDP, common layers and protocols.",
        },
        {
            "name": "Routing & Switching",
            "slug": "routing_switching",
            "category": "networks",
            "aliases": ["routing", "switching", "δρομολόγηση", "μεταγωγή"],
            "description": "Routing/switching fundamentals, VLANs, basic routing concepts.",
        },
        {
            "name": "Subnetting",
            "slug": "subnetting",
            "category": "networks",
            "aliases": ["subnet", "subnets", "υποδικτυωση", "υποδίκτυα", "cidr"],
            "description": "CIDR, subnet masks, subnet calculation.",
        },
        {
            "name": "Network Security Basics",
            "slug": "network_security_basics",
            "category": "security",
            "aliases": ["network security", "ασφάλεια δικτύων", "firewall basics", "acl"],
            "description": "Basic network security: segmentation, firewalls, ACLs.",
        },
        {
            "name": "Linux Basics",
            "slug": "linux_basics",
            "category": "systems",
            "aliases": ["linux", "bash", "shell", "linux fundamentals", "τερματικο"],
            "description": "Basic Linux usage: files, processes, permissions, networking tools.",
        },
    ]

    stmt = sa.text(
        """
        INSERT INTO skills (name, slug, category, aliases, description)
        VALUES (:name, :slug, :category, CAST(:aliases AS JSONB), :description)
        ON CONFLICT (slug)
        DO UPDATE SET
          name = EXCLUDED.name,
          category = EXCLUDED.category,
          aliases = EXCLUDED.aliases,
          description = EXCLUDED.description
        """
    )

    for s in skills:
        conn.execute(
            stmt,
            {
                "name": s["name"],
                "slug": s["slug"],
                "category": s["category"],
                "aliases": json.dumps(s["aliases"]),  # ✅ serialized JSON string
                "description": s["description"],
            },
        )


def downgrade() -> None:
    conn = op.get_bind()
    slugs = [
        "networking_basics",
        "tcp_ip",
        "routing_switching",
        "subnetting",
        "network_security_basics",
        "linux_basics",
    ]

    # ✅ safe + simple
    conn.execute(
        sa.text("DELETE FROM skills WHERE slug = ANY(:slugs)"),
        {"slugs": slugs},
    )