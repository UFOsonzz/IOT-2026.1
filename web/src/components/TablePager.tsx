import { ChevronLeft, ChevronRight } from "lucide-react";

const PAGE_SIZES = [50, 100, 200, 500];
const BUTTON =
  "flex items-center gap-1 rounded-md border border-line px-3 py-1.5 font-semibold text-ink transition-colors hover:border-muted disabled:opacity-40 disabled:hover:border-line";

interface Props {
  pageNumber: number;
  pageSize: number;
  canGoNewer: boolean;
  canGoOlder: boolean;
  onNewer: () => void;
  onOlder: () => void;
  onPageSizeChange: (size: number) => void;
}

export function TablePager(props: Props) {
  return (
    <nav
      aria-label="Phân trang"
      className="flex flex-wrap items-center justify-between gap-3 border-t border-line px-5 py-3 text-sm text-muted md:px-7"
    >
      <label className="flex items-center gap-2">
        Số dòng mỗi trang
        <select
          value={props.pageSize}
          onChange={(event) => props.onPageSizeChange(Number(event.target.value))}
          className="rounded-md border border-line bg-panel px-2 py-1.5 text-ink hover:border-muted"
        >
          {PAGE_SIZES.map((size) => (
            <option key={size}>{size}</option>
          ))}
        </select>
      </label>
      <div className="flex items-center gap-3">
        <span className="tabular-nums">Trang {props.pageNumber}</span>
        <button type="button" onClick={props.onNewer} disabled={!props.canGoNewer} className={BUTTON}>
          <ChevronLeft className="size-4" />
          Mới hơn
        </button>
        <button type="button" onClick={props.onOlder} disabled={!props.canGoOlder} className={BUTTON}>
          Cũ hơn
          <ChevronRight className="size-4" />
        </button>
      </div>
    </nav>
  );
}
