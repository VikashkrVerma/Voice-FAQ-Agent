import React, { createContext, useContext, useState, useEffect } from 'react';
import axios from 'axios';
import toast from 'react-hot-toast';

const AuthContext = createContext();

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};

export const AuthProvider = ({ children }) => {
  // Set default user to bypass authentication
  const [user, setUser] = useState({
    id: 1,
    email: 'admin@company.com',
    name: 'Admin User',
    role: 'admin'
  });
  const [loading, setLoading] = useState(false);
  const [token, setToken] = useState('demo-token');

  // Configure axios defaults
  useEffect(() => {
    if (token) {
      axios.defaults.headers.common['Authorization'] = `Bearer ${token}`;
    } else {
      delete axios.defaults.headers.common['Authorization'];
    }
  }, [token]);

  // Skip authentication check - user is already set
  useEffect(() => {
    setLoading(false);
  }, []);

  const login = async (email, password) => {
    try {
      setLoading(true);
      const response = await axios.post('/auth/login', {
        email,
        password
      });

      const { access_token, user_id } = response.data;
      
      // Store token
      localStorage.setItem('token', access_token);
      setToken(access_token);
      
      // Set axios header
      axios.defaults.headers.common['Authorization'] = `Bearer ${access_token}`;
      
      // Get user profile
      const profileResponse = await axios.get('/auth/profile');
      setUser(profileResponse.data);
      
      toast.success('Login successful!');
      return { success: true };
    } catch (error) {
      const message = error.response?.data?.detail || 'Login failed';
      toast.error(message);
      return { success: false, error: message };
    } finally {
      setLoading(false);
    }
  };

  const register = async (userData) => {
    try {
      setLoading(true);
      const response = await axios.post('/auth/register', userData);

      const { access_token, user_id } = response.data;
      
      // Store token
      localStorage.setItem('token', access_token);
      setToken(access_token);
      
      // Set axios header
      axios.defaults.headers.common['Authorization'] = `Bearer ${access_token}`;
      
      // Get user profile
      const profileResponse = await axios.get('/auth/profile');
      setUser(profileResponse.data);
      
      toast.success('Registration successful!');
      return { success: true };
    } catch (error) {
      const message = error.response?.data?.detail || 'Registration failed';
      toast.error(message);
      return { success: false, error: message };
    } finally {
      setLoading(false);
    }
  };

  const logout = () => {
    localStorage.removeItem('token');
    setToken(null);
    setUser(null);
    delete axios.defaults.headers.common['Authorization'];
    toast.success('Logged out successfully');
  };

  const hasPermission = (permission) => {
    if (!user) return false;
    
    const rolePermissions = {
      employee: ['ask_questions', 'view_own_profile'],
      hr: ['ask_questions', 'view_own_profile', 'view_hr_documents', 'upload_hr_documents'],
      it: ['ask_questions', 'view_own_profile', 'view_it_documents', 'upload_it_documents'],
      admin: ['ask_questions', 'view_own_profile', 'view_hr_documents', 'upload_hr_documents', 'view_it_documents', 'upload_it_documents', 'admin_access', 'upload_documents', 'manage_users']
    };
    
    const userPermissions = rolePermissions[user.role] || [];
    return userPermissions.includes(permission);
  };

  const value = {
    user,
    loading,
    login,
    register,
    logout,
    hasPermission
  };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
};
