// MSW Node Setup
// This file is used to set up MSW for Node.js environment (tests)

import { setupServer } from 'msw/node';
import { handlers } from './handlers';

export const server = setupServer(...handlers);