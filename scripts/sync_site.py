#!/usr/bin/env python3
"""Sync the public Hugo site from a management-site snapshot.

Usage:
    python3 scripts/sync_site.py [path/to/lab_snapshot.json]

The snapshot intentionally excludes email addresses and password data.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import yaml
from PIL import Image, ImageDraw

try:
    import cv2
except ImportError:
    cv2 = None

ROOT = Path(__file__).resolve().parents[1]
AUTHORS = ROOT / "content" / "authors"
POSTS = ROOT / "content" / "post"
DATA = ROOT / "data" / "lab_snapshot.json"
AVATARS = ROOT / "static" / "avatars"
FACE_MODEL = ROOT / ".sync-materials" / "face_detection_yunet_2023mar.onnx"

MISSING_SLUGS = {
    5: "zhouwei",
    16: "linenci",
    34: "shiyulong",
    36: "liuyueying",
    40: "yuzirui",
    41: "liangzhaokai",
    42: "dongpeixuan",
    43: "yuzhiyu",
    44: "wuyihua",
    46: "member-46",
    47: "member-47",
    48: "member-48",
}

SCHOOL_BY_DOMAIN = {
    "ruc.edu.cn": "中国人民大学",
    "fudan.edu.cn": "复旦大学",
    "ecnu.edu.cn": "华东师范大学",
    "bjut.edu.cn": "北京工业大学",
    "my.utexas.edu": "德克萨斯大学奥斯汀分校",
    "link.cuhk.edu.hk": "香港中文大学",
    "student.xjtlu.edu.cn": "西交利物浦大学",
    "student.cumtb.edu.cn": "中国矿业大学",
}

PALETTE = [
    ("#E9D8C8", "#9B5D3F", "#4B4037"),
    ("#DCE5D5", "#60765A", "#3F4B3A"),
    ("#E8DFC9", "#9A784C", "#514635"),
    ("#D9E2E1", "#587370", "#394A48"),
    ("#EAD9D4", "#9C6255", "#513D38"),
]


def read_profile(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 4)
    if end < 0:
        return {}, text
    data = yaml.safe_load(text[4:end]) or {}
    return data, text[end + 4 :].lstrip("\n")


def write_profile(path: Path, data: dict, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    front = yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=1000)
    body_text = body.strip()
    suffix = f"\n{body_text}\n" if body_text else ""
    path.write_text(f"---\n{front}---\n{suffix}", encoding="utf-8")


def avatar_path(profile_dir: Path) -> Path | None:
    for ext in ("png", "jpg", "jpeg", "webp"):
        candidate = profile_dir / f"avatar.{ext}"
        if candidate.exists():
            return candidate
    return None


def make_cartoon_avatar(path: Path, seed: int) -> None:
    bg, shirt, hair = PALETTE[seed % len(PALETTE)]
    image = Image.new("RGB", (320, 320), bg)
    draw = ImageDraw.Draw(image)
    draw.ellipse((42, 228, 278, 342), fill=shirt)
    draw.ellipse((105, 82, 215, 206), fill="#F1D2B8")
    draw.pieslice((96, 58, 224, 154), 180, 360, fill=hair)
    draw.ellipse((102, 104, 116, 118), fill="#3E352E")
    draw.ellipse((204, 104, 218, 118), fill="#3E352E")
    draw.arc((139, 139, 181, 170), 15, 165, fill="#A86F58", width=4)
    draw.rounded_rectangle((132, 194, 188, 232), radius=12, fill="#F1D2B8")
    image.save(path, "PNG")


def make_square_avatar(source: Path, target: Path) -> None:
    """Create a face-aware square thumbnail so portraits keep the full head."""
    image = Image.open(source).convert("RGB")
    if image.width == image.height:
        image = image.resize((512, 512), Image.Resampling.LANCZOS)
    else:
        crop = (0, (image.height - image.width) // 2, image.width, (image.height + image.width) // 2)
        if cv2 is not None and FACE_MODEL.exists():
            bgr = cv2.imread(str(source))
            if bgr is not None:
                height_px, width_px = bgr.shape[:2]
                detector = cv2.FaceDetectorYN_create(str(FACE_MODEL), "", (width_px, height_px), score_threshold=0.65)
                faces = detector.detect(bgr)[1]
                if faces is not None and len(faces):
                    x, y, width, height = max(faces, key=lambda box: box[2] * box[3])[:4]
                    side = min(int(max(width * 2.05, height * 2.35)), image.width, image.height)
                    center_x = x + width / 2
                    center_y = y + height * 0.43
                    left = int(center_x - side / 2)
                    top = int(center_y - side / 2)
                    left = max(0, min(left, image.width - side))
                    top = max(0, min(top, image.height - side))
                    crop = (left, top, left + side, top + side)
        image = image.crop(crop).resize((512, 512), Image.Resampling.LANCZOS)
    if target.suffix.lower() in {".jpg", ".jpeg"}:
        image.save(target, "JPEG", quality=92, optimize=True)
    else:
        image.save(target, "PNG", optimize=True)


def school_from_email(email: str) -> str:
    domain = email.lower().split("@")[-1]
    for suffix, school in SCHOOL_BY_DOMAIN.items():
        if domain == suffix or domain.endswith("." + suffix):
            return school
    return ""


def display_role(user: dict) -> str:
    """Format a two-line identity matching the graduate members section."""
    identity = user.get("display_identity") or user.get("title") or "实验室成员"
    school = user.get("school", "")
    short_school = {
        "中国人民大学信息学院": "人大信息学院",
        "中国人民大学智慧治理学院": "人大智慧治理学院",
        "中国人民大学中法学院": "人大中法学院",
    }.get(school, "")
    prefix = short_school or school
    if prefix and identity.startswith(prefix + " "):
        identity = identity[len(prefix) + 1 :].strip()
    if school and school not in identity:
        return f"{identity}<br><br>{school}"
    return identity


def people_group(user: dict, profile: dict | None) -> str:
    role = user["role"]
    if role == "director":
        return "实验室主任"
    if role == "teacher":
        return "实验室教师"
    if role == "deputy":
        return "实验室管理"
    if user.get("people_group") in ("在读博士生", "在读硕士生", "本科先锋队", "外部实习生"):
        return user["people_group"]
    existing = (profile or {}).get("user_groups") or []
    for group in ("在读博士生", "在读硕士生", "本科先锋队", "外部实习生"):
        if group in existing:
            return group
    title = user.get("title", "")
    if "博士" in title:
        return "在读博士生"
    if "硕士" in title:
        return "在读硕士生"
    if "本科" in title and user.get("is_ruc"):
        return "本科先锋队"
    return "外部实习生"


def ensure_orgs(profile: dict | None, user: dict) -> list[dict]:
    if profile and profile.get("organizations"):
        return profile["organizations"]
    school = "中国人民大学" if user.get("is_ruc") else school_from_email(user.get("email", ""))
    if not school:
        return []
    return [{"name": school}]


def main() -> None:
    snapshot_path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DATA
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    users = snapshot["users"]
    current_names = {user["name"] for user in users}

    profiles: dict[str, tuple[Path, dict, str]] = {}
    for path in AUTHORS.glob("*/_index.md"):
        data, body = read_profile(path)
        if data.get("title"):
            profiles.setdefault(data["title"], []).append((path, data, body))

    chosen: dict[str, tuple[Path, dict, str]] = {}
    for user in users:
        candidates = profiles.get(user["name"], [])
        preferred_slug = MISSING_SLUGS.get(user["id"])
        preferred_path = AUTHORS / preferred_slug / "_index.md" if preferred_slug else None
        if preferred_path and preferred_path.exists():
            preferred_profile, preferred_body = read_profile(preferred_path)
            chosen[user["name"]] = (preferred_path, preferred_profile, preferred_body)
        elif candidates:
            candidates = sorted(
                candidates,
                key=lambda item: any(group in (item[1].get("user_groups") or []) for group in ("毕业研究生", "访问见习生")),
            )
            chosen[user["name"]] = candidates[0]
        else:
            slug = preferred_slug or f"member-{user['id']}"
            chosen[user["name"]] = (AUTHORS / slug / "_index.md", {}, "")

    AVATARS.mkdir(parents=True, exist_ok=True)
    for existing in AVATARS.glob("*-avatar.*"):
        existing.unlink()

    for user in users:
        path, profile, body = chosen[user["name"]]
        group = people_group(user, profile)
        orgs = ensure_orgs(profile, user)
        is_ruc = bool(user.get("is_ruc")) or any(org.get("name") == "中国人民大学" for org in orgs)
        user["is_ruc"] = is_ruc
        user["slug"] = path.parent.name
        user["people_group"] = group
        user["avatar"] = f"avatar.{avatar_path(path.parent).suffix.lstrip('.').lower()}" if avatar_path(path.parent) else "avatar.png"

        if not avatar_path(path.parent):
            path.parent.mkdir(parents=True, exist_ok=True)
            make_cartoon_avatar(path.parent / "avatar.png", user["id"])

        make_square_avatar(avatar_path(path.parent), AVATARS / f"{user['slug']}-{user['avatar']}")

        interests = profile.get("interests") or []
        if not interests:
            focus = []
            for name in user.get("groups", []):
                definition = next((item for item in snapshot["groups"] if item["name"] == name), None)
                if definition:
                    focus.extend([part.strip() for part in definition["focus"].replace("，", "、").split("、") if part.strip()])
            interests = list(dict.fromkeys(focus))[:6]

        bio = profile.get("bio") if profile and profile.get("bio") not in (None, "", "...", "略") else f"研究方向：{'、'.join(user.get('groups') or ['待更新'])}。"

        updated = dict(profile)
        updated.update({
            "title": user["name"],
            "first_name": user["name"][1:] if len(user["name"]) > 1 else user["name"],
            "last_name": user["name"][0],
            "superuser": user["role"] == "director",
            "role": display_role(user),
            "display_order": user.get("display_order", 0),
            "organizations": orgs,
            "bio": bio,
            "interests": interests,
            "user_groups": ["实习人员"] if group in ("本科先锋队", "外部实习生") else [group],
        })
        write_profile(path, updated, body)

    # Keep the public team page aligned with the management list while preserving old profiles.
    active_groups = {"实验室主任", "实验室教师", "实验室管理", "合作研究者", "在读博士生", "在读硕士生", "实习人员", "外部实习生", "本科先锋队"}
    for name, candidates in profiles.items():
        selected_path = chosen[name][0] if name in chosen else None
        for path, profile, body in candidates:
            if path == selected_path:
                continue
            groups = profile.get("user_groups") or []
            if active_groups.intersection(groups):
                profile["user_groups"] = [
                    "往届本科成员" if group == "本科先锋队" else "往届成员" if group in active_groups else group
                    for group in groups
                ]
                write_profile(path, profile, body)

    # Replace the five legacy direction pages with the four current research groups.
    if POSTS.exists():
        for child in POSTS.iterdir():
            if child.is_dir():
                shutil.rmtree(child)
    POSTS.mkdir(parents=True, exist_ok=True)

    group_slugs = {
        "知识记忆小组": "knowledge-memory",
        "多模因果小组": "multimodal-causal",
        "可信检索小组": "trustworthy-retrieval",
        "多模智能小组": "multimodal-intelligence",
    }
    for index, group in enumerate(snapshot["groups"], start=1):
        slug = group_slugs[group["name"]]
        page_dir = POSTS / slug
        page_dir.mkdir(parents=True, exist_ok=True)
        source_image = ROOT / "assets" / "media" / "groups" / f"{group['name']}封面.png"
        if source_image.exists():
            shutil.copy2(source_image, page_dir / "featured.png")
        focus_items = "".join(f"- {item.strip()}\n" for item in group["focus"].replace("，", "、").split("、") if item.strip())
        page = f"""---
title: {group['name']}
date: 2026-12-22
priority: {index}
summary: {group['focus']}
authors: []
design:
  css_class: lab-group-page
---

## 小组简介

{group['description']}

## 研究方向

{focus_items}
## 指导老师

{{{{< group-members "{group['name']}" "teachers" >}}}}

## 小组成员

{{{{< group-members "{group['name']}" "students" >}}}}
"""
        (page_dir / "index.md").write_text(page, encoding="utf-8")

    snapshot_path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"SYNCED_USERS={len(users)}")
    print("GROUP_COUNTS=" + json.dumps({group['name']: sum(group['name'] in user.get('groups', []) for user in users) for group in snapshot['groups']}, ensure_ascii=False))
    print("PIONEERS=" + json.dumps([user['name'] for user in users if user.get('people_group') == '本科先锋队' and user.get('is_ruc')], ensure_ascii=False))


if __name__ == "__main__":
    main()
