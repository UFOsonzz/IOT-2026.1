import { Unplug } from "lucide-react";
import { formatTimestamp } from "../lib/time";

interface Props {
  since: string | null;
  lastReadingAt: string | number | null | undefined;
}

export function SensorFaultBanner({ since, lastReadingAt }: Props) {
  return (
    <section role="alert" className="rounded-xl border-2 border-orange-500 bg-orange-950/70 p-4 flex items-center gap-3">
      <Unplug className="w-7 h-7 text-orange-400 shrink-0" />
      <div>
        <h2 className="text-orange-100 font-bold text-sm md:text-base">
          MẤT TÍN HIỆU CẢM BIẾN từ {formatTimestamp(since)}
        </h2>
        <p className="text-orange-200 text-xs md:text-sm">
          Thiết bị vẫn kết nối nhưng không đo được. Số đo bên dưới là lần đo cuối, lúc {formatTimestamp(lastReadingAt)}.
          Kiểm tra dây và nguồn của cảm biến.
        </p>
      </div>
    </section>
  );
}
