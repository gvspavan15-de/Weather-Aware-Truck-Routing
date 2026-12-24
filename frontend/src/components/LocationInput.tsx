import React, { useEffect, useRef, useState } from "react";
import { MapPin } from "lucide-react";
import { api } from "../api";
import type { LocationOption } from "../types";

interface LocationInputProps {
  label: string;
  placeholder: string;
  value: string;
  onChange: (name: string, coords?: { lat: number; lng: number } | null) => void;
  dotColor?: string;
}

export const LocationInput: React.FC<LocationInputProps> = ({
  label,
  placeholder,
  value,
  onChange,
  dotColor = "#0ea5e9",
}) => {
  const [open, setOpen] = useState(false);
  const [suggestions, setSuggestions] = useState<LocationOption[]>([]);
  const [loading, setLoading] = useState(false);
  const wrapperRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  useEffect(() => {
    if (!open) return;
    const timer = setTimeout(async () => {
      setLoading(true);
      try {
        const res = await api.searchLocations(value);
        setSuggestions(res.results);
      } catch {
        setSuggestions([]);
      } finally {
        setLoading(false);
      }
    }, 220);
    return () => clearTimeout(timer);
  }, [value, open]);

  return (
    <div className="form-group" ref={wrapperRef}>
      <label className="form-label">
        <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
          <span style={{ width: 9, height: 9, borderRadius: "50%", background: dotColor }} />
          {label}
        </span>
      </label>
      <input
        type="text"
        className="input"
        placeholder={placeholder}
        value={value}
        onFocus={() => setOpen(true)}
        onChange={(e) => {
          onChange(e.target.value, null);
          setOpen(true);
        }}
        autoComplete="off"
      />
      {open && (loading || suggestions.length > 0) && (
        <div className="autocomplete-list">
          {loading && suggestions.length === 0 && (
            <div className="autocomplete-item" style={{ color: "#64748b" }}>
              Searching locations...
            </div>
          )}
          {suggestions.map((opt) => (
            <div
              key={`${opt.name}-${opt.lat}-${opt.lng}`}
              className="autocomplete-item"
              onMouseDown={() => {
                onChange(opt.name, { lat: opt.lat, lng: opt.lng });
                setOpen(false);
              }}
            >
              <MapPin size={13} color={dotColor} style={{ flexShrink: 0 }} />
              <span>{opt.name}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
