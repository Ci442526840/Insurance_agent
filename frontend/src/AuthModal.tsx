import { LockOutlined, MailOutlined, UserOutlined } from '@ant-design/icons';
import { Alert, Form, Input, Modal, Tabs } from 'antd';
import { useState } from 'react';

import { login, register } from './api';
import type { AuthSession } from './types';

interface AuthModalProps {
  open: boolean;
  onCancel: () => void;
  onSuccess: (session: AuthSession) => void;
}

interface LoginValues {
  username: string;
  password: string;
}

interface RegisterValues extends LoginValues {
  email: string;
  display_name?: string;
}

export function AuthModal({ open, onCancel, onSuccess }: AuthModalProps) {
  const [tab, setTab] = useState<'login' | 'register'>('login');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [loginForm] = Form.useForm<LoginValues>();
  const [registerForm] = Form.useForm<RegisterValues>();

  function close() {
    setError('');
    setLoading(false);
    onCancel();
  }

  async function submitLogin(values: LoginValues) {
    setError('');
    setLoading(true);
    try {
      onSuccess(await login(values.username, values.password));
      loginForm.resetFields();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : '登录失败，请稍后重试');
    } finally {
      setLoading(false);
    }
  }

  async function submitRegister(values: RegisterValues) {
    setError('');
    setLoading(true);
    try {
      onSuccess(
        await register(values.username, values.email, values.password, values.display_name),
      );
      registerForm.resetFields();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : '注册失败，请稍后重试');
    } finally {
      setLoading(false);
    }
  }

  return (
    <Modal
      open={open}
      title={null}
      footer={null}
      width={420}
      onCancel={close}
      destroyOnHidden
      centered
    >
      <div className="auth-modal__header">
        <h2>欢迎来到安心保</h2>
        <p>登录后可使用智能顾问服务</p>
      </div>

      <Tabs
        activeKey={tab}
        onChange={(key) => {
          setTab(key as 'login' | 'register');
          setError('');
        }}
        items={[
          {
            key: 'login',
            label: '登录',
            children: (
              <Form<LoginValues>
                form={loginForm}
                layout="vertical"
                initialValues={{ username: 'demo', password: 'demo123' }}
                onFinish={submitLogin}
                requiredMark={false}
              >
                <Form.Item
                  label="用户名"
                  name="username"
                  rules={[{ required: true, message: '请输入用户名' }]}
                >
                  <Input prefix={<UserOutlined />} size="large" autoComplete="username" />
                </Form.Item>
                <Form.Item
                  label="密码"
                  name="password"
                  rules={[{ required: true, message: '请输入密码' }]}
                >
                  <Input.Password prefix={<LockOutlined />} size="large" autoComplete="current-password" />
                </Form.Item>
              </Form>
            ),
          },
          {
            key: 'register',
            label: '注册',
            children: (
              <Form<RegisterValues>
                form={registerForm}
                layout="vertical"
                onFinish={submitRegister}
                requiredMark={false}
              >
                <Form.Item
                  label="用户名"
                  name="username"
                  rules={[{ required: true, min: 3, message: '用户名至少 3 个字符' }]}
                >
                  <Input prefix={<UserOutlined />} size="large" autoComplete="username" />
                </Form.Item>
                <Form.Item
                  label="邮箱"
                  name="email"
                  rules={[{ required: true, type: 'email', message: '请输入有效邮箱' }]}
                >
                  <Input prefix={<MailOutlined />} size="large" autoComplete="email" />
                </Form.Item>
                <Form.Item
                  label="昵称"
                  name="display_name"
                >
                  <Input size="large" placeholder="选填" />
                </Form.Item>
                <Form.Item
                  label="密码"
                  name="password"
                  rules={[{ required: true, min: 6, message: '密码至少需要 6 位' }]}
                >
                  <Input.Password prefix={<LockOutlined />} size="large" autoComplete="new-password" />
                </Form.Item>
              </Form>
            ),
          },
        ]}
      />

      {error && (
        <div className="auth-modal__alert">
          <Alert type="error" message={error} showIcon />
        </div>
      )}

      <button
        className="auth-submit"
        type="button"
        disabled={loading}
        onClick={() => {
          if (tab === 'login') {
            void loginForm.submit();
          } else {
            void registerForm.submit();
          }
        }}
      >
        {loading ? '处理中...' : tab === 'login' ? '登录' : '注册并登录'}
      </button>
    </Modal>
  );
}
