import React from 'react';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Tooltip,
  Filler,
  Legend,
} from 'chart.js';
import ChartDataLabels from 'chartjs-plugin-datalabels';
import { Line } from 'react-chartjs-2';

ChartJS.register(ChartDataLabels, CategoryScale, LinearScale, PointElement, LineElement, Tooltip, Filler, Legend);

export default function DemandTrendChart({ data }) {
  if (!data || data.length === 0) {
    return (
      <div className="flex items-center justify-center h-40 text-stone-400 text-sm font-semibold">
        No history data available yet
      </div>
    );
  }

  // Handle both array of objects (real data) and mixed format (dummy data)
  const sorted = [...data]
    .filter(d => !d.meal_type || d.meal_type === 'lunch')
    .slice(0, 14)
    .reverse();

  const chartData = {
    labels: sorted.map((d, i) => d.date || `Day ${i + 1}`),
    datasets: [
      {
        label: 'Actual',
        data: sorted.map(d => d.actual_count || 0),
        borderColor: '#f97316',
        backgroundColor: 'rgba(249,115,22,0.10)',
        fill: true,
        tension: 0.45,
        pointBackgroundColor: '#f97316',
        pointRadius: 4,
        pointHoverRadius: 6,
        borderWidth: 2,
      },
      {
        label: 'Predicted',
        data: sorted.map(d => d.predicted_count || 0),
        borderColor: '#c7b9a8',
        borderDash: [5, 4],
        backgroundColor: 'transparent',
        tension: 0.45,
        pointRadius: 3,
        pointBackgroundColor: '#c7b9a8',
        borderWidth: 1.5,
      },
    ],
  };

  const options = {
    responsive: true,
    plugins: {
      datalabels: {
        display: true,
        anchor: 'top',
        align: 'top',
        offset: 8,
        font: { size: 11, weight: 600, family: 'Inter' },
        color: '#1c1917',
        formatter: (value, context) => {
          return value.toFixed(0);
        },
      },
      legend: {
        labels: {
          color: '#78716c',
          font: { size: 12, family: 'Inter', weight: 700 },
          boxWidth: 12,
          boxHeight: 12,
          usePointStyle: true,
        },
      },
      tooltip: {
        backgroundColor: '#fff',
        titleColor: '#1c1917',
        bodyColor: '#57534e',
        borderColor: '#e7e5e4',
        borderWidth: 1,
      },
    },
    scales: {
      x: {
        ticks: { color: '#a8a29e', maxRotation: 45, font: { size: 12, weight: 500, family: 'Inter' } },
        grid: { display: false },
      },
      y: {
        ticks: { color: '#a8a29e', font: { size: 12, weight: 500, family: 'Inter' } },
        grid: { color: '#f5f5f4', drawBorder: false },
        beginAtZero: false,
      },
    },
  };

  return <Line data={chartData} options={options} />;
}
