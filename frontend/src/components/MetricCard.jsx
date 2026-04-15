import React from 'react';

const MetricCard = ({ title, value, icon: Icon, trend, trendValue, color = 'blue' }) => {
    const colorClasses = {
        blue: 'text-blue-600 bg-blue-50 border-blue-100',
        green: 'text-emerald-600 bg-emerald-50 border-emerald-100',
        purple: 'text-purple-600 bg-purple-50 border-purple-100',
        orange: 'text-orange-600 bg-orange-50 border-orange-100',
        indigo: 'text-indigo-600 bg-indigo-50 border-indigo-100',
    };

    const iconColorClass = colorClasses[color] || colorClasses.blue;

    return (
        <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6 transition-all hover:shadow-xl hover:-translate-y-1 group animate-in fade-in slide-in-from-top-4 duration-500">
            <div className="flex justify-between items-start">
                <div className="space-y-2">
                    <p className="text-[10px] font-black text-gray-400 uppercase tracking-widest leading-none">{title}</p>
                    <h3 className="text-3xl font-black text-gray-800 tracking-tight tabular-nums">
                        {value}
                    </h3>
                    
                    {trend && (
                        <div className={`flex items-center gap-1 mt-1 text-[11px] font-bold ${trend === 'up' ? 'text-emerald-600' : 'text-rose-600'}`}>
                            <span className="flex items-center bg-white px-1.5 py-0.5 rounded shadow-sm border border-gray-50">
                                {trendValue}
                            </span>
                            <span className="text-gray-400 font-medium lowercase">nas últimas 24h</span>
                        </div>
                    )}
                </div>
                
                <div className={`p-4 rounded-xl ${iconColorClass} border shadow-inner transition-transform group-hover:scale-110 duration-300`}>
                    <Icon size={24} />
                </div>
            </div>
            
            {/* Subtle bottom progress-like bar for decoration */}
            <div className="mt-6 h-1 w-full bg-gray-50 rounded-full overflow-hidden">
                <div className={`h-full w-2/3 rounded-full opacity-30 bg-gradient-to-r ${color === 'blue' ? 'from-blue-400 to-blue-600' : 'from-gray-400 to-gray-600'}`}></div>
            </div>
        </div>
    );
};

export default MetricCard;
