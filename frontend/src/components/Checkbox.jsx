import React from 'react';

const Checkbox = ({ id, label, checked, onChange, disabled = false, className = '' }) => {
    return (
        <div className={`flex items-center ${className}`}>
            <input
                id={id}
                type="checkbox"
                checked={checked}
                onChange={onChange}
                disabled={disabled}
                className="w-4 h-4 text-indigo-600 bg-white border-gray-300 rounded focus:ring-indigo-500 focus:ring-2 disabled:opacity-50 cursor-pointer"
            />
            {label && (
                <label htmlFor={id} className={`ml-2 text-sm font-medium ${disabled ? 'text-gray-400' : 'text-gray-900'} cursor-pointer`}>
                    {label}
                </label>
            )}
        </div>
    );
};

export default Checkbox;
