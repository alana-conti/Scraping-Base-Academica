import { useState, useEffect, useMemo, useRef } from 'react';
import { foldText } from '../utils/text';

// Máximo de itens desenhados de uma vez (a lista completa tem milhares de palavras)
const MAX_VISIBLE_OPTIONS = 50;

/**
 * Campo de texto com lista suspensa de palavras-chave.
 * `suggestions` = [{ palavra, frequencia }] já ordenado por frequência (maior primeiro).
 * `children` são os chips das palavras já selecionadas, desenhados antes do input.
 */
const KeywordCombobox = ({
    suggestions,
    selected,
    onSelect,
    onSubmitText,
    children,
    testIdPrefix = 'keyword-combobox',
    placeholder = 'Buscar ou adicionar palavra-chave',
}) => {
    const [query, setQuery] = useState('');
    const [open, setOpen] = useState(false);
    const [activeIndex, setActiveIndex] = useState(-1);
    const rootRef = useRef(null);
    const listRef = useRef(null);

    // Filtra por "contém" sem acento/caixa, mantendo a ordem do ranking e escondendo as já selecionadas
    const matches = useMemo(() => {
        const term = foldText(query.trim());
        const chosen = new Set(selected);
        return suggestions.filter(s => !chosen.has(s.palavra) && (!term || foldText(s.palavra).includes(term)));
    }, [suggestions, selected, query]);
    const visible = matches.slice(0, MAX_VISIBLE_OPTIONS);

    useEffect(() => {
        if (!open) return undefined;
        const onMouseDown = (e) => {
            if (rootRef.current && !rootRef.current.contains(e.target)) setOpen(false);
        };
        // Captura: roda antes do React remover da árvore o item clicado (que sai da lista ao ser escolhido)
        document.addEventListener('mousedown', onMouseDown, true);
        return () => document.removeEventListener('mousedown', onMouseDown, true);
    }, [open]);

    useEffect(() => {
        if (activeIndex < 0 || !listRef.current) return;
        const el = listRef.current.children[activeIndex];
        if (el && el.scrollIntoView) el.scrollIntoView({ block: 'nearest' });
    }, [activeIndex]);

    const choose = (palavra) => {
        setQuery('');
        setActiveIndex(-1);
        onSelect(palavra);
    };

    const handleKeyDown = (e) => {
        if (e.key === 'ArrowDown') {
            e.preventDefault();
            setOpen(true);
            setActiveIndex(i => Math.min(i + 1, visible.length - 1));
        } else if (e.key === 'ArrowUp') {
            e.preventDefault();
            setActiveIndex(i => Math.max(i - 1, -1));
        } else if (e.key === 'Enter') {
            e.preventDefault();
            if (activeIndex >= 0 && visible[activeIndex]) {
                choose(visible[activeIndex].palavra);
            } else if (query.trim()) {
                const text = query.trim();
                setQuery('');
                setActiveIndex(-1);
                onSubmitText(text);
            }
        } else if (e.key === 'Escape') {
            setOpen(false);
            setActiveIndex(-1);
        }
    };

    const listId = `${testIdPrefix}-listbox`;

    return (
        <div ref={rootRef} className="relative">
            <div className="flex flex-wrap gap-2 items-center p-2 border border-gray-300 rounded-md bg-gray-50 min-h-[42px]">
                {children}
                <input
                    type="text"
                    role="combobox"
                    aria-expanded={open}
                    aria-controls={listId}
                    aria-autocomplete="list"
                    aria-activedescendant={activeIndex >= 0 ? `${testIdPrefix}-option-${activeIndex}` : undefined}
                    data-testid={`${testIdPrefix}-input`}
                    value={query}
                    onChange={(e) => { setQuery(e.target.value); setActiveIndex(-1); setOpen(true); }}
                    onFocus={() => setOpen(true)}
                    onClick={() => setOpen(true)}
                    onKeyDown={handleKeyDown}
                    placeholder={placeholder}
                    autoComplete="off"
                    className="flex-1 bg-transparent border-none focus:ring-0 text-sm min-w-[150px] p-1 outline-none"
                />
            </div>
            {open && (
                <div
                    data-testid={`${testIdPrefix}-dropdown`}
                    className="absolute left-0 right-0 top-full mt-1 z-30 bg-white border border-gray-200 rounded-md shadow-lg"
                >
                    <ul
                        id={listId}
                        ref={listRef}
                        role="listbox"
                        className="max-h-72 overflow-y-auto py-1"
                    >
                        {visible.map((s, i) => (
                            <li
                                key={s.palavra}
                                id={`${testIdPrefix}-option-${i}`}
                                role="option"
                                aria-selected={i === activeIndex}
                                data-testid={`${testIdPrefix}-option`}
                                // mousedown (e não click) com preventDefault: o input não perde o foco e a lista continua aberta
                                onMouseDown={(e) => { e.preventDefault(); choose(s.palavra); }}
                                onMouseEnter={() => setActiveIndex(i)}
                                className={`flex items-center justify-between gap-4 px-3 py-1.5 text-sm cursor-pointer ${i === activeIndex ? 'bg-blue-50 text-blue-900' : 'text-gray-700 hover:bg-gray-50'}`}
                            >
                                <span className="truncate">{s.palavra}</span>
                                <span data-testid={`${testIdPrefix}-option-freq`} className="shrink-0 text-xs font-semibold text-gray-500 tabular-nums">
                                    {s.frequencia.toLocaleString('pt-BR')}
                                </span>
                            </li>
                        ))}
                    </ul>
                    {matches.length === 0 && (
                        <div data-testid={`${testIdPrefix}-empty`} className="px-3 py-3 text-sm text-gray-500 italic">
                            Nenhuma palavra-chave encontrada.
                        </div>
                    )}
                    {matches.length > MAX_VISIBLE_OPTIONS && (
                        <div data-testid={`${testIdPrefix}-more`} className="px-3 py-2 text-xs text-gray-500 border-t border-gray-100">
                            Mostrando {MAX_VISIBLE_OPTIONS} de {matches.length.toLocaleString('pt-BR')} — continue digitando para refinar.
                        </div>
                    )}
                </div>
            )}
        </div>
    );
};

export default KeywordCombobox;
