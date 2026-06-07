import type { Config } from 'tailwindcss'

const config: Config = {
  content: [
    './src/pages/**/*.{js,ts,jsx,tsx,mdx}',
    './src/components/**/*.{js,ts,jsx,tsx,mdx}',
    './src/app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      fontFamily: {
        serif: ['var(--font-serif)', 'Noto Serif SC', 'Songti SC', 'Georgia', 'serif'],
        sans: ['var(--font-sans)', 'Noto Sans SC', 'PingFang SC', 'system-ui', 'sans-serif'],
      },
      colors: {
        primary: {
          50: '#f0faf5',
          100: '#d4f0e1',
          200: '#a6dfc0',
          300: '#72c99b',
          400: '#4aad7c',
          500: '#228B5E',
          600: '#1b7349',
          700: '#165c3c',
          800: '#11462f',
          900: '#0c2d1e',
          950: '#061710',
        },
        accent: {
          50: '#fdf8ed',
          100: '#f9edd0',
          200: '#f2db9a',
          300: '#ebc563',
          400: '#e5b240',
          500: '#C49A38',
          600: '#A68330',
          700: '#896928',
          800: '#6b5020',
          900: '#4D3A18',
          950: '#291F0E',
        },
        success: {
          50: '#f0faf5',
          100: '#d4f0e1',
          200: '#a6dfc0',
          300: '#72c99b',
          400: '#4aad7c',
          500: '#228B5E',
          600: '#1b7349',
          700: '#165c3c',
          800: '#11462f',
          900: '#0c2d1e',
          950: '#061710',
        },
        warning: {
          50: '#fdf8ed',
          100: '#f9edd0',
          200: '#f2db9a',
          300: '#ebc563',
          400: '#e5b240',
          500: '#C49A38',
          600: '#A68330',
          700: '#896928',
          800: '#6b5020',
          900: '#4D3A18',
          950: '#291F0E',
        },
        danger: {
          50: '#fef1f1',
          100: '#fee0e0',
          200: '#fecaca',
          300: '#fca4a4',
          400: '#f87070',
          500: '#BF4040',
          600: '#A03333',
          700: '#842828',
          800: '#661E1E',
          900: '#491414',
          950: '#280B0B',
        },
      },
      animation: {
        'fade-in': 'fadeIn 0.5s cubic-bezier(0.16, 1, 0.3, 1)',
        'slide-up': 'slideUp 0.5s cubic-bezier(0.16, 1, 0.3, 1)',
        'slide-down': 'slideDown 0.3s cubic-bezier(0.16, 1, 0.3, 1)',
        'streaming-dot': 'streamingDot 1.4s infinite ease-in-out both',
        'pulse-slow': 'pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'spin-slow': 'spin 3s linear infinite',
      },
      keyframes: {
        fadeIn: {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        slideUp: {
          '0%': { opacity: '0', transform: 'translateY(16px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        slideDown: {
          '0%': { opacity: '0', transform: 'translateY(-10px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        streamingDot: {
          '0%, 80%, 100%': { transform: 'scale(0)' },
          '40%': { transform: 'scale(1)' },
        },
      },
      typography: {
        DEFAULT: {
          css: {
            maxWidth: 'none',
            code: {
              backgroundColor: '#f4f3ef',
              padding: '0.125rem 0.25rem',
              borderRadius: '0.25rem',
              fontWeight: '400',
            },
            'code::before': { content: '""' },
            'code::after': { content: '""' },
          },
        },
      },
    },
  },
  plugins: [
    require('tailwindcss-animate'),
  ],
}

export default config
