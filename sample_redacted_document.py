import argparse
import json
import os
from PIL import ImageDraw

try:
    from pdf2image import convert_from_path
except Exception:
    convert_from_path = None

try:
    from PIL import Image
except Exception:
    Image = None

try:
    import numpy as np
except Exception:
    np = None

def has_unapplied_redactions(pdf_path):
    # Visual detection only (pdf2image)
    if Image is None or np is None or convert_from_path is None:
        return False
    boxes = detect_visual_redactions(pdf_path, return_boxes=True)
    return len(boxes) > 0


def detect_visual_redactions(pdf_path, dpi=150, dark_thresh=100, row_frac=0.25, col_frac=0.25, min_area_frac=0.0005, solidity_thresh=0.7, return_boxes=False):
    """
    Rasterize each page and look for large, nearly-solid dark rectangular areas.
    Heuristic: find row and column runs where the fraction of dark pixels is high,
    intersect them to form rectangle candidates, and verify solidity.
    """
    if convert_from_path is None:
        return [] if return_boxes else False

    imgs = convert_from_path(pdf_path, dpi=dpi)
    all_boxes = []
    for pno, img in enumerate(imgs):
        gray = img.convert("L")
        arr = np.array(gray)
        mask = arr < dark_thresh  # dark pixels
        h, w = mask.shape

        # compute row/col projections
        row_sums = mask.sum(axis=1)
        col_sums = mask.sum(axis=0)

        row_runs = _find_runs(row_sums, w, row_frac)
        col_runs = _find_runs(col_sums, h, col_frac)

        page_boxes = []
        for r0, r1 in row_runs:
            for c0, c1 in col_runs:
                area = (r1 - r0) * (c1 - c0)
                area_frac = area / (h * w)
                if area_frac < min_area_frac:
                    continue
                region = mask[r0:r1, c0:c1]
                solidity = region.sum() / float(area)
                if solidity >= solidity_thresh:
                    # bbox in pixel coords: (x0, y0, x1, y1)
                    page_boxes.append((int(c0), int(r0), int(c1), int(r1)))

        # connected components
        comp_boxes = _find_components(mask, int(h * w * min_area_frac), solidity_thresh)
        if comp_boxes:
            page_boxes.extend(comp_boxes)

        # normalize/annotate page index and collect
        for b in page_boxes:
            all_boxes.append({"page": pno, "bbox": b, "pixels": [w, h]})
    if return_boxes:
        return all_boxes
    return len(all_boxes) > 0


def _find_runs(sums, length, frac_thresh):
    runs = []
    thresh = length * frac_thresh
    in_run = False
    start = 0
    for i, val in enumerate(sums):
        if val >= thresh:
            if not in_run:
                in_run = True
                start = i
        else:
            if in_run:
                runs.append((start, i))
                in_run = False
    if in_run:
        runs.append((start, len(sums)))
    return runs


def _find_components(mask, min_area_pixels, solidity_thresh=0.6):
    h, w = mask.shape
    visited = np.zeros_like(mask, dtype=bool)
    boxes = []
    for i in range(h):
        for j in range(w):
            if not mask[i, j] or visited[i, j]:
                continue
            # flood fill
            stack = [(i, j)]
            visited[i, j] = True
            count = 0
            rmin = i; rmax = i; cmin = j; cmax = j
            while stack:
                r, c = stack.pop()
                count += 1
                if r < rmin: rmin = r
                if r > rmax: rmax = r
                if c < cmin: cmin = c
                if c > cmax: cmax = c
                for dr, dc in ((1,0),(-1,0),(0,1),(0,-1)):
                    nr, nc = r+dr, c+dc
                    if 0 <= nr < h and 0 <= nc < w and mask[nr, nc] and not visited[nr, nc]:
                        visited[nr, nc] = True
                        stack.append((nr, nc))
            bbox_area = (rmax - rmin + 1) * (cmax - cmin + 1)
            if count >= min_area_pixels:
                solidity = float(count) / bbox_area if bbox_area > 0 else 0.0
                if solidity >= solidity_thresh:
                    boxes.append((int(cmin), int(rmin), int(cmax), int(rmax)))
    return boxes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Detect unapplied or visible redactions in a PDF and optionally produce overlays.")
    parser.add_argument("pdf", help="Path to PDF file")
    parser.add_argument("--dpi", type=int, default=150)
    parser.add_argument("--dark-thresh", type=int, default=100)
    parser.add_argument("--row-frac", type=float, default=0.25)
    parser.add_argument("--col-frac", type=float, default=0.25)
    parser.add_argument("--min-area-frac", type=float, default=0.0005)
    parser.add_argument("--solidity", type=float, default=0.7)
    parser.add_argument("--report-dir", help="Directory to write overlays and report JSON")
    parser.add_argument("--save-pdf-overlays", action="store_true", help="Save combined PDF of overlay images")
    parser.add_argument("--json-report", help="Path to write JSON report (overrides --report-dir)" )
    args = parser.parse_args()

    pdf_path = args.pdf

    # annotation-based detection removed (visual detection only)
    annot_found = False

    # visual detection with returned boxes
    boxes = detect_visual_redactions(pdf_path, dpi=args.dpi, dark_thresh=args.dark_thresh,
                                     row_frac=args.row_frac, col_frac=args.col_frac,
                                     min_area_frac=args.min_area_frac, solidity_thresh=args.solidity,
                                     return_boxes=True)

    found = annot_found or (len(boxes) > 0)

    if found:
        print(f"The document '{pdf_path}' contains unapplied or visible redactions.")
    else:
        print(f"The document '{pdf_path}' does not contain any unapplied or visible redactions.")

    # generate report/overlays if requested
    out_dir = None
    if args.report_dir:
        out_dir = args.report_dir
        os.makedirs(out_dir, exist_ok=True)
        overlay_paths = []
        if convert_from_path is None:
            print("pdf2image is not available; cannot create overlays")
        else:
            imgs = convert_from_path(pdf_path, dpi=args.dpi)
            for pno, img in enumerate(imgs):
                # filter boxes for this page
                page_boxes = [b['bbox'] for b in boxes if b['page'] == pno]
                if not page_boxes:
                    continue
                if img.mode != 'RGBA':
                    img = img.convert('RGBA')
                draw = ImageDraw.Draw(img)
                for (x0, y0, x1, y1) in page_boxes:
                    draw.rectangle([x0, y0, x1, y1], outline=(255,0,0,255), width=4)
                out_path = os.path.join(out_dir, f"page_{pno+1}_overlay.png")
                img.save(out_path)
                overlay_paths.append(out_path)

        # save combined PDF of overlays if requested
        if args.save_pdf_overlays and overlay_paths:
            imgs = [Image.open(p).convert('RGB') for p in overlay_paths]
            pdf_out = os.path.join(out_dir, 'overlays.pdf')
            imgs[0].save(pdf_out, save_all=True, append_images=imgs[1:])

        # write JSON report
        report_path = args.json_report if args.json_report else os.path.join(out_dir, 'report.json')
        report = {
            'pdf': pdf_path,
            'annotation_redactions': annot_found,
            'visual_redactions': boxes,
        }
        with open(report_path, 'w') as f:
            json.dump(report, f, indent=2)

        print(f"Report written to: {report_path}")
        if args.save_pdf_overlays and overlay_paths:
            print(f"Overlay PDF written to: {pdf_out}")
        elif overlay_paths:
            print(f"Overlay images written to: {out_dir}")