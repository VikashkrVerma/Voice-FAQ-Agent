import React, { useState, useEffect } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { Link } from 'react-router-dom';
import {
  MessageCircle,
  FileText,
  Users,
  TrendingUp,
  Clock,
  CheckCircle,
  AlertCircle,
  Mic,
  MicOff
} from 'lucide-react';
import axios from 'axios';

const Dashboard = () => {
  const { user, hasPermission } = useAuth();
  const [stats, setStats] = useState({
    totalQuestions: 0,
    totalDocuments: 0,
    totalUsers: 0,
    recentActivity: []
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchDashboardData();
  }, []);

  const fetchDashboardData = async () => {
    try {
      setLoading(true);
      
      // Fetch documents count
      const documentsResponse = await axios.get('/documents');
      const documentsCount = documentsResponse.data.documents?.length || 0;
      
      // Fetch users count (admin only)
      let usersCount = 0;
      if (hasPermission('admin_access')) {
        try {
          const usersResponse = await axios.get('/admin/users');
          usersCount = usersResponse.data.users?.length || 0;
        } catch (error) {
          console.log('Could not fetch users count');
        }
      }
      
      setStats({
        totalQuestions: 0, // This would come from a questions endpoint
        totalDocuments: documentsCount,
        totalUsers: usersCount,
        recentActivity: []
      });
    } catch (error) {
      console.error('Error fetching dashboard data:', error);
    } finally {
      setLoading(false);
    }
  };

  const quickActions = [
    {
      name: 'Ask a Question',
      description: 'Use voice or text to ask about policies',
      href: '/voice-chat',
      icon: MessageCircle,
      color: 'bg-blue-500',
      hoverColor: 'hover:bg-blue-600'
    },
    {
      name: 'Browse Documents',
      description: 'View and manage policy documents',
      href: '/documents',
      icon: FileText,
      color: 'bg-green-500',
      hoverColor: 'hover:bg-green-600'
    }
  ];

  // Add admin action if user has admin permissions
  if (hasPermission('admin_access')) {
    quickActions.push({
      name: 'Admin Panel',
      description: 'Manage users and system settings',
      href: '/admin',
      icon: Users,
      color: 'bg-purple-500',
      hoverColor: 'hover:bg-purple-600'
    });
  }

  const getGreeting = () => {
    const hour = new Date().getHours();
    if (hour < 12) return 'Good morning';
    if (hour < 18) return 'Good afternoon';
    return 'Good evening';
  };

  const getRoleDescription = (role) => {
    const descriptions = {
      employee: 'You can ask questions about company policies and procedures.',
      hr: 'You can ask questions and manage HR-related documents.',
      it: 'You can ask questions and manage IT-related documents.',
      admin: 'You have full access to all system features and user management.'
    };
    return descriptions[role] || descriptions.employee;
  };

  if (loading) {
    return (
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="animate-pulse">
          <div className="h-8 bg-gray-200 rounded w-1/4 mb-6"></div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
            {[1, 2, 3].map((i) => (
              <div key={i} className="h-32 bg-gray-200 rounded-lg"></div>
            ))}
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {[1, 2].map((i) => (
              <div key={i} className="h-64 bg-gray-200 rounded-lg"></div>
            ))}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      {/* Welcome Section */}
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900">
          {getGreeting()}, {user?.full_name}!
        </h1>
        <p className="mt-2 text-lg text-gray-600">
          {getRoleDescription(user?.role)}
        </p>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
        <div className="card">
          <div className="flex items-center">
            <div className="flex-shrink-0">
              <MessageCircle className="h-8 w-8 text-blue-600" />
            </div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-500">Questions Asked</p>
              <p className="text-2xl font-semibold text-gray-900">{stats.totalQuestions}</p>
            </div>
          </div>
        </div>

        <div className="card">
          <div className="flex items-center">
            <div className="flex-shrink-0">
              <FileText className="h-8 w-8 text-green-600" />
            </div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-500">Documents Available</p>
              <p className="text-2xl font-semibold text-gray-900">{stats.totalDocuments}</p>
            </div>
          </div>
        </div>

        {hasPermission('admin_access') && (
          <div className="card">
            <div className="flex items-center">
              <div className="flex-shrink-0">
                <Users className="h-8 w-8 text-purple-600" />
              </div>
              <div className="ml-4">
                <p className="text-sm font-medium text-gray-500">Total Users</p>
                <p className="text-2xl font-semibold text-gray-900">{stats.totalUsers}</p>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Quick Actions */}
      <div className="mb-8">
        <h2 className="text-xl font-semibold text-gray-900 mb-4">Quick Actions</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {quickActions.map((action) => (
            <Link
              key={action.name}
              to={action.href}
              className="card hover:shadow-md transition-shadow duration-200 group"
            >
              <div className="flex items-center">
                <div className={`flex-shrink-0 p-3 rounded-lg ${action.color} ${action.hoverColor} transition-colors duration-200`}>
                  <action.icon className="h-6 w-6 text-white" />
                </div>
                <div className="ml-4">
                  <h3 className="text-lg font-medium text-gray-900 group-hover:text-blue-600 transition-colors duration-200">
                    {action.name}
                  </h3>
                  <p className="text-sm text-gray-500">{action.description}</p>
                </div>
              </div>
            </Link>
          ))}
        </div>
      </div>

      {/* Features Overview */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Voice Features */}
        <div className="card">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Voice Features</h3>
          <div className="space-y-4">
            <div className="flex items-center">
              <Mic className="h-5 w-5 text-green-600 mr-3" />
              <div>
                <p className="text-sm font-medium text-gray-900">Voice Input</p>
                <p className="text-xs text-gray-500">Ask questions using your voice</p>
              </div>
            </div>
            <div className="flex items-center">
              <MicOff className="h-5 w-5 text-blue-600 mr-3" />
              <div>
                <p className="text-sm font-medium text-gray-900">Voice Output</p>
                <p className="text-xs text-gray-500">Listen to answers with text-to-speech</p>
              </div>
            </div>
            <div className="flex items-center">
              <CheckCircle className="h-5 w-5 text-purple-600 mr-3" />
              <div>
                <p className="text-sm font-medium text-gray-900">Smart Citations</p>
                <p className="text-xs text-gray-500">Get source references for all answers</p>
              </div>
            </div>
          </div>
        </div>

        {/* System Status */}
        <div className="card">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">System Status</h3>
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center">
                <div className="h-2 w-2 bg-green-500 rounded-full mr-3"></div>
                <span className="text-sm text-gray-900">Voice Processing</span>
              </div>
              <span className="text-xs text-green-600 font-medium">Online</span>
            </div>
            <div className="flex items-center justify-between">
              <div className="flex items-center">
                <div className="h-2 w-2 bg-green-500 rounded-full mr-3"></div>
                <span className="text-sm text-gray-900">Document Search</span>
              </div>
              <span className="text-xs text-green-600 font-medium">Online</span>
            </div>
            <div className="flex items-center justify-between">
              <div className="flex items-center">
                <div className="h-2 w-2 bg-green-500 rounded-full mr-3"></div>
                <span className="text-sm text-gray-900">AI Assistant</span>
              </div>
              <span className="text-xs text-green-600 font-medium">Online</span>
            </div>
          </div>
        </div>
      </div>

      {/* Getting Started */}
      <div className="mt-8 card">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Getting Started</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div>
            <h4 className="font-medium text-gray-900 mb-2">Try Voice Chat</h4>
            <p className="text-sm text-gray-600 mb-3">
              Click the microphone button to ask questions using your voice, or type your questions directly.
            </p>
            <Link
              to="/voice-chat"
              className="btn-primary inline-flex items-center"
            >
              <MessageCircle className="h-4 w-4 mr-2" />
              Start Voice Chat
            </Link>
          </div>
          <div>
            <h4 className="font-medium text-gray-900 mb-2">Browse Documents</h4>
            <p className="text-sm text-gray-600 mb-3">
              View and manage organizational documents including HR policies, IT procedures, and company guidelines.
            </p>
            <Link
              to="/documents"
              className="btn-primary inline-flex items-center"
            >
              <FileText className="h-4 w-4 mr-2" />
              View Documents
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;
