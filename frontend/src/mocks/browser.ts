// MSW Browser Setup
// This file is used to register the Service Worker for API mocking in the browser

import { setupWorker } from 'msw/browser';
import { handlers } from './handlers';

export const worker = setupWorker(...handlers);