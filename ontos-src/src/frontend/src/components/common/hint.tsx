import * as React from 'react';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';

interface HintProps {
  text?: string;
  side?: 'top' | 'right' | 'bottom' | 'left';
  children: React.ReactElement;
}

/** Wraps one element and shows a short explanation on hover or keyboard focus. */
export function Hint({ text, side = 'top', children }: HintProps) {
  if (!text) return children;
  return (
    <TooltipProvider delayDuration={150}>
      <Tooltip>
        <TooltipTrigger asChild>{children}</TooltipTrigger>
        <TooltipContent side={side} className="max-w-xs text-xs leading-snug">
          {text}
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
}
