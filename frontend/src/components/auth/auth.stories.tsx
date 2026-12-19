import type { Meta, StoryObj } from "@storybook/react-vite";

import { AuthCard } from "./auth-card";
import { LoginFlow } from "./login-flow";
import { ForgotPasswordForm, InvitationForm, ResetPasswordForm } from "./password-forms";
import { RecoveryCodes } from "./recovery-codes";

const QR = `data:image/svg+xml;base64,${btoa(
  '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect width="10" height="10" fill="#fff"/><rect x="1" y="1" width="3" height="3"/></svg>',
)}`;

const meta = {
  title: "Autenticação/Login",
  component: LoginFlow,
  args: { nextPath: "/app", onAuthenticated: () => undefined },
  decorators: [
    (Story) => (
      <AuthCard brand="Colégio Exemplo">
        <Story />
      </AuthCard>
    ),
  ],
} satisfies Meta<typeof LoginFlow>;

export default meta;
type Story = StoryObj<typeof meta>;

/** T-001 */
export const Credenciais: Story = {};
/** T-002 */
export const CodigoMfa: Story = { args: { initialStep: { name: "mfa" } } };
/** T-005, etapa 1/2 */
export const ConfigurarMfa: Story = {
  args: {
    initialStep: { name: "mfa_setup" },
    initialSetup: { secret: "JBSWY3DPEHPK3PXP", qr: QR },
  },
};
/** T-005, etapa 2/2 */
export const CodigosDeRecuperacao: Story = {
  args: {
    initialStep: {
      name: "recovery",
      codes: ["AB12-CD34", "EF56-GH78", "IJ90-KL12", "MN34-OP56", "QR78-ST90", "UV12-WX34"],
    },
  },
};
/** T-003 (Console) */
export const EscolherContexto: Story = {
  args: {
    initialStep: {
      name: "select",
      options: [
        { target: "platform", type: "platform", tenant: null, url: null },
        {
          target: "tenant:1",
          type: "tenant",
          tenant: { id: "1", slug: "colegioexemplo", display_name: "Colégio Exemplo" },
          url: "https://colegioexemplo.alvorvia.com.br/login",
        },
      ],
    },
  },
};

export const RecuperarSenha: Story = {
  render: () => <ForgotPasswordForm />,
};
export const NovaSenha: Story = {
  render: () => <ResetPasswordForm uid="u" token="t" />,
};
export const AceitarConvite: Story = {
  render: () => <InvitationForm token="t" />,
};
export const CodigosAvulsos: Story = {
  render: () => <RecoveryCodes codes={["AB12-CD34", "EF56-GH78"]} onFinish={() => undefined} />,
};
