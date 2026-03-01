"use client";

interface Props {
  score: number; // 0-100
}

export default function ScoreGauge({ score }: Props) {
  const clampedScore = Math.min(100, Math.max(0, score));

  const { label, colorClass, ringColor, bgColor, textColor } =
    getScoreAppearance(clampedScore);

  // SVG arc parameters
  const radius = 70;
  const cx = 90;
  const cy = 90;
  const strokeWidth = 12;
  const circumference = Math.PI * radius; // half-circle
  const offset = circumference - (clampedScore / 100) * circumference;

  return (
    <div className="flex flex-col items-center">
      <div className={`relative flex items-center justify-center rounded-full p-2 ${bgColor}`}>
        <svg
          width="180"
          height="110"
          viewBox="0 0 180 110"
          className="overflow-visible"
        >
          {/* Background arc */}
          <path
            d={`M ${cx - radius} ${cy} A ${radius} ${radius} 0 0 1 ${cx + radius} ${cy}`}
            fill="none"
            stroke="#e2e8f0"
            strokeWidth={strokeWidth}
            strokeLinecap="round"
          />
          {/* Foreground arc */}
          <path
            d={`M ${cx - radius} ${cy} A ${radius} ${radius} 0 0 1 ${cx + radius} ${cy}`}
            fill="none"
            stroke={ringColor}
            strokeWidth={strokeWidth}
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={offset}
            className="transition-all duration-1000 ease-out"
            style={{ transformOrigin: `${cx}px ${cy}px` }}
          />
        </svg>

        {/* Score text overlay */}
        <div className="absolute inset-0 flex flex-col items-center justify-end pb-4">
          <span className={`text-4xl font-extrabold leading-none ${textColor}`}>
            {clampedScore.toFixed(1)}
            <span className="text-xl">%</span>
          </span>
          <span className={`text-xs font-semibold mt-1 uppercase tracking-widest ${textColor} opacity-80`}>
            {label}
          </span>
        </div>
      </div>

      {/* Legend */}
      <div className="mt-4 flex gap-4 text-xs text-slate-500">
        <span className="flex items-center gap-1.5">
          <span className="inline-block h-2.5 w-2.5 rounded-full bg-green-400" />
          Original (&lt;30%)
        </span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block h-2.5 w-2.5 rounded-full bg-yellow-400" />
          Moderate (30–60%)
        </span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block h-2.5 w-2.5 rounded-full bg-red-400" />
          High (&gt;60%)
        </span>
      </div>
    </div>
  );
}

function getScoreAppearance(score: number) {
  if (score < 30) {
    return {
      label: "Original",
      colorClass: "text-green-600",
      ringColor: "#22c55e",
      bgColor: "bg-green-50",
      textColor: "text-green-700",
    };
  } else if (score < 60) {
    return {
      label: "Moderate",
      colorClass: "text-yellow-600",
      ringColor: "#eab308",
      bgColor: "bg-yellow-50",
      textColor: "text-yellow-700",
    };
  } else {
    return {
      label: "High Similarity",
      colorClass: "text-red-600",
      ringColor: "#ef4444",
      bgColor: "bg-red-50",
      textColor: "text-red-700",
    };
  }
}
