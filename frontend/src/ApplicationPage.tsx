import {
  ArrowLeftOutlined,
  CheckCircleOutlined,
  FileTextOutlined,
  HeartOutlined,
  IdcardOutlined,
  PayCircleOutlined,
  SafetyCertificateOutlined,
} from '@ant-design/icons';
import { Alert, Button, Steps } from 'antd';
import { useState } from 'react';

import type { AuthSession } from './types';

interface ApplicationPageProps {
  session: AuthSession;
  onBack: () => void;
}

const APPLICATION_STEPS = [
  { title: '保费试算', icon: <PayCircleOutlined /> },
  { title: '客户告知', icon: <FileTextOutlined /> },
  { title: '健康告知', icon: <HeartOutlined /> },
  { title: '保单信息', icon: <IdcardOutlined /> },
  { title: '确认支付', icon: <CheckCircleOutlined /> },
];

export function ApplicationPage({ session, onBack }: ApplicationPageProps) {
  const params = new URLSearchParams(window.location.search);
  const productId = params.get('product_id');
  const [currentStep, setCurrentStep] = useState(0);
  const [paying, setPaying] = useState(false);
  const [paid, setPaid] = useState(false);

  async function pay() {
    if (paying || paid) return;
    setPaying(true);
    // 演示版：支付为虚拟流程，不调用后端接口，也不改动真实保单状态。
    await new Promise((resolve) => setTimeout(resolve, 600));
    setPaying(false);
    setPaid(true);
  }

  const isLastStep = currentStep === APPLICATION_STEPS.length - 1;

  return (
    <div className="application-page">
      <header className="advisor-header">
        <div className="brand">
          <span className="brand__mark"><SafetyCertificateOutlined /></span>
          <span><strong>安心保</strong><small>投保流程</small></span>
        </div>
        <div>
          <span>{session.user.displayName || session.user.username}</span>
          <Button icon={<ArrowLeftOutlined />} onClick={onBack}>返回顾问</Button>
        </div>
      </header>

      <main className="application-shell">
        <section className="application-header">
          <div>
            <span>当前产品</span>
            <h1>{productId ? `产品 ID：${productId}` : '未选择产品'}</h1>
            <p>投保以页面流程为主，顾问负责解释条款、填写项和注意事项。</p>
          </div>
        </section>

        <section className="application-flow">
          <Steps current={paid ? APPLICATION_STEPS.length : currentStep} items={APPLICATION_STEPS} />
          {paid ? (
            <Alert
              showIcon
              type="success"
              message="投保成功（演示）"
              description="这是虚拟支付流程，未产生真实订单或保单。你可以回到顾问，体验保单与理赔查询。"
            />
          ) : (
            <div className="application-step-body">
              <h2>{APPLICATION_STEPS[currentStep].title}</h2>
              <p>演示版本暂不填写本步骤内容，点击按钮直接进入下一步。</p>
              <div className="application-actions">
                {currentStep > 0 ? (
                  <Button onClick={() => setCurrentStep((step) => step - 1)}>上一步</Button>
                ) : null}
                {isLastStep ? (
                  <Button
                    type="primary"
                    icon={<PayCircleOutlined />}
                    loading={paying}
                    onClick={() => void pay()}
                  >
                    支付（演示）
                  </Button>
                ) : (
                  <Button type="primary" onClick={() => setCurrentStep((step) => step + 1)}>
                    下一步
                  </Button>
                )}
              </div>
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
