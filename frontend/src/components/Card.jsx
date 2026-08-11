import React from 'react'

const Card = ({ children, title, headerExtra, action, className = '', ...props }) => {
    const extraContent = headerExtra || action;
    return (
        <div className={`bg-white overflow-hidden shadow rounded-lg border border-gray-100 ${className}`} {...props}>
            {(title || extraContent) && (
                <div className="px-4 py-5 sm:px-6 border-b border-gray-100 flex items-center justify-between">
                    {title ? (
                        typeof title === 'string' ? (
                            <h3 className="text-lg leading-6 font-medium text-gray-900">{title}</h3>
                        ) : (
                            title
                        )
                    ) : <div />}
                    {extraContent && <div>{extraContent}</div>}
                </div>
            )}
            <div className="px-4 py-5 sm:p-6">
                {children}
            </div>
        </div>
    )
}

export default Card
