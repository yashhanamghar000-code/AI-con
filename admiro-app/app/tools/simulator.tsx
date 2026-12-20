import { withFeature } from '@/lib/appConfig';
import { withAccess } from '@/components/RequireAccess';
import { SimulatorScreen } from '@/components/Planner';

export default withAccess(withFeature('simulator', SimulatorScreen));
